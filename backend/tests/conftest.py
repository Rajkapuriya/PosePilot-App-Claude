"""Test fixtures.

- Real PostgreSQL 16 via `pgserver` (embedded binaries; no Docker required), schema built by
  running the actual Alembic migrations.
- Redis -> fakeredis, S3 -> moto, email/tasks/social -> in-memory doubles.
"""

import asyncio
import os
import subprocess
import time
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import asyncpg
import boto3
import pgserver
import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from botocore.client import Config
from fakeredis import FakeAsyncRedis
from httpx import ASGITransport, AsyncClient
from moto import mock_aws
from sqlalchemy import text

from app.cli import seed_legal_drafts
from app.core.config import Settings
from app.core.container import Container
from app.core.db import create_engine, create_sessionmaker
from app.core.errors import AppError, ErrorCode
from app.main import create_app
from app.models.user import AuthProvider
from app.providers.ai.mock import MockFaults, build_mock_providers
from app.providers.email import InMemoryEmailSender
from app.providers.moderation import MockModerationService
from app.providers.storage import S3ObjectStorage
from app.providers.tasks import RecordingTaskQueue
from app.security.rate_limit import RateLimiter
from app.security.social import SocialIdentity

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DB = "posepilot_test"
BUCKET = "posepilot-test-media"


@pytest.fixture(scope="session")
def pg_base_uri() -> Iterator[str]:
    """Admin URI of a Postgres server.

    CI / Docker set PP_TEST_DATABASE_URL (e.g. postgresql://user:pw@localhost:5432/postgres).
    Otherwise an embedded server is started and left running between local runs, because
    cold starts on Windows can exceed pgserver's fixed 10 s startup timeout.
    """
    external = os.environ.get("PP_TEST_DATABASE_URL")
    if external:
        yield external
        return
    # Not in the OS temp folder: Windows cleanup removes empty directories Postgres needs.
    data_dir = BACKEND_DIR / ".testdata" / "postgres"
    data_dir.parent.mkdir(exist_ok=True)
    last_error: Exception | None = None
    for _ in range(3):
        try:
            server = pgserver.get_server(str(data_dir), cleanup_mode=None)  # type: ignore[attr-defined]
            break
        except subprocess.TimeoutExpired as exc:  # server usually finishes starting anyway
            last_error = exc
            time.sleep(5)
    else:
        raise RuntimeError("Embedded PostgreSQL failed to start") from last_error
    yield server.get_uri()


@pytest.fixture(scope="session")
def database_url(pg_base_uri: str) -> str:
    async def recreate() -> None:
        conn = await asyncpg.connect(pg_base_uri)
        try:
            await conn.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
            await conn.execute(f"CREATE DATABASE {TEST_DB}")
        finally:
            await conn.close()

    asyncio.run(recreate())
    base = pg_base_uri.rsplit("/", 1)[0].replace("postgresql://", "postgresql+asyncpg://")
    url = f"{base}/{TEST_DB}"
    cfg = AlembicConfig(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")

    async def seed() -> None:
        from app.core.db import create_engine as make_engine
        from app.services.pose_library import seed_pose_templates

        engine = make_engine(Settings(env="test", database_url=url))
        async with create_sessionmaker(engine)() as db:
            await seed_pose_templates(db)
        await engine.dispose()

    asyncio.run(seed())
    return url


@pytest.fixture(scope="session")
def settings(database_url: str) -> Settings:
    return Settings(
        env="test",
        database_url=database_url,
        database_pool_size=5,
        email_provider="memory",
        s3_bucket=BUCKET,
        s3_region="us-east-1",
        log_json=False,
        log_level="WARNING",
        rl_auth_per_ip_per_min=1000,
        feature_flags={
            "guest_mode": True,
            "generation.enabled": True,
            "references.authorized_others": False,
        },
    )


@pytest.fixture(scope="session")
def aws() -> Iterator[None]:
    os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
    os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        boto3.client("s3", region_name="us-east-1").create_bucket(Bucket=BUCKET)
        yield


@dataclass
class FakeSocialVerifier:
    identities: dict[str, SocialIdentity] = field(default_factory=dict)

    async def verify(
        self, provider: AuthProvider, id_token: str, nonce: str | None
    ) -> SocialIdentity:
        identity = self.identities.get(id_token)
        if identity is None or identity.provider is not provider:
            raise AppError(ErrorCode.SOCIAL_TOKEN_INVALID, 401, "Invalid social token")
        return identity


@pytest.fixture(scope="session")
def ai_faults() -> MockFaults:
    return MockFaults()


@pytest.fixture(scope="session")
async def container(
    settings: Settings, aws: None, ai_faults: MockFaults
) -> AsyncIterator[Container]:
    engine = create_engine(settings)
    redis = FakeAsyncRedis(decode_responses=True)
    c = Container(
        settings=settings,
        engine=engine,
        sessionmaker=create_sessionmaker(engine),
        redis=redis,
        rate_limiter=RateLimiter(redis),
        storage=S3ObjectStorage(
            settings,
            client=boto3.client(
                "s3", region_name="us-east-1", config=Config(signature_version="s3v4")
            ),
        ),
        email=InMemoryEmailSender(),
        tasks=RecordingTaskQueue(),
        social=FakeSocialVerifier(),
        moderation=MockModerationService(),
        ai=build_mock_providers(ai_faults),
    )
    yield c
    await engine.dispose()


# pose_templates is seeded once per session and intentionally not truncated.
TABLES = (
    "refresh_tokens, user_sessions, one_time_tokens, auth_identities, consent_records, "
    "media_assets, user_profiles, users, legal_document_versions, audit_logs, "
    "reference_profiles, reference_images, destinations, scene_analyses, "
    "photoshoot_sessions, photoshoot_reference_profiles, generation_jobs, generated_poses, "
    "pose_instructions, favorite_poses, captured_photos, credit_balances, credit_ledger, "
    "ai_provider_usage"
)


@pytest.fixture(autouse=True)
async def _clean(container: Container, ai_faults: MockFaults) -> AsyncIterator[None]:
    ai_faults.clear()
    container.settings.feature_flags["generation.enabled"] = True
    async with container.engine.begin() as conn:
        # TRUNCATE does not fire row-level append-only triggers.
        await conn.execute(text(f"TRUNCATE {TABLES} CASCADE"))
    await container.redis.flushall()
    assert isinstance(container.email, InMemoryEmailSender)
    container.email.outbox.clear()
    assert isinstance(container.tasks, RecordingTaskQueue)
    container.tasks.tasks.clear()
    assert isinstance(container.social, FakeSocialVerifier)
    container.social.identities.clear()
    assert isinstance(container.moderation, MockModerationService)
    container.moderation._blocked.clear()
    async with container.sessionmaker() as db:
        await seed_legal_drafts(db, "https://legal.example.invalid")
    yield


@pytest.fixture
async def client(container: Container, settings: Settings) -> AsyncIterator[AsyncClient]:
    app = create_app(settings, container)
    app.state.container = container  # ASGITransport does not run lifespan
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


API = "/api/v1"
PASSWORD = "correct-horse-42"


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def register(client: AsyncClient, email: str = "ana@example.com") -> dict[str, Any]:
    resp = await client.post(
        f"{API}/auth/register",
        json={"email": email, "password": PASSWORD, "confirm_over_18": True},
    )
    assert resp.status_code == 201, resp.text
    data: dict[str, Any] = resp.json()
    return data


async def grant(client: AsyncClient, token: str, *purposes: str) -> dict[str, Any]:
    summary = (await client.get(f"{API}/users/me/consents", headers=bearer(token))).json()
    by_purpose = {c["purpose"]: c for c in summary["consents"]}
    changes = []
    for p in purposes:
        doc = by_purpose[p]["current_document"]
        changes.append(
            {"purpose": p, "granted": True, "document_version_id": doc["id"] if doc else None}
        )
    resp = await client.post(
        f"{API}/users/me/consents", json={"changes": changes}, headers=bearer(token)
    )
    assert resp.status_code == 200, resp.text
    result: dict[str, Any] = resp.json()
    return result


async def member(client: AsyncClient, email: str = "ana@example.com") -> dict[str, Any]:
    """Registered user with Terms, Privacy and image-processing consent."""
    tokens = await register(client, email)
    await grant(
        client, tokens["access_token"], "terms_of_service", "privacy_policy", "image_processing"
    )
    return tokens
