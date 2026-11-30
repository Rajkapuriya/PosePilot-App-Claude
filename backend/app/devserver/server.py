"""Docker-free development stack in one process: `uv run python -m app.devserver`.

PostgreSQL (embedded binaries, real server) · Redis (in-process fake) · S3 (signed local files)
· Celery (in-process queue) · SMTP (a mailbox page). Data persists in backend/.devdata.
The same migrations, services and task code run here as in deployed environments.
"""

import asyncio
import html
import secrets
import socket
import subprocess
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Any

import asyncpg
from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi import APIRouter, FastAPI
from fastapi.responses import HTMLResponse
from pydantic import SecretStr

from app.core.config import Settings
from app.core.container import Container, _build_ai, _build_moderation
from app.core.db import create_engine, create_sessionmaker
from app.devserver.storage import LocalObjectStorage, storage_router
from app.devserver.tasks import InlineTaskQueue, maintenance_loop, resume_interrupted
from app.main import create_app
from app.providers.email import InMemoryEmailSender
from app.security.rate_limit import RateLimiter
from app.security.social import JwksSocialTokenVerifier

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = BACKEND_DIR / ".devdata"
DB_NAME = "posepilot_dev"


def lan_ip() -> str:
    """This machine's LAN address (a UDP connect selects the route; nothing is sent)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))
            return str(probe.getsockname()[0])
        except OSError:
            return "127.0.0.1"


def dev_secret(data_dir: Path, name: str) -> str:
    """Random per-machine secret: the dev API is reachable on your Wi-Fi, so no shared defaults."""
    path = data_dir / f"{name}.secret"
    if not path.exists():
        data_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(secrets.token_urlsafe(48), encoding="utf-8")
    return path.read_text(encoding="utf-8").strip()


def start_postgres(data_dir: Path) -> str:
    """Start the embedded server (listens on loopback only) and return its admin URI."""
    import pgserver

    data_dir.mkdir(parents=True, exist_ok=True)

    last: Exception | None = None
    for _ in range(4):
        try:
            # Left running between restarts: cold starts on Windows exceed pgserver's timeout.
            server = pgserver.get_server(str(data_dir / "postgres"), cleanup_mode=None)  # type: ignore[attr-defined]
            uri: str = server.get_uri()
            return uri
        except subprocess.TimeoutExpired as exc:  # usually still starting
            last = exc
            time.sleep(5)
    raise RuntimeError("Embedded PostgreSQL failed to start") from last


def prepare_database(admin_uri: str, db_name: str = DB_NAME) -> str:
    async def ensure() -> None:
        conn = await asyncpg.connect(admin_uri)
        try:
            exists = await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", db_name)
            if not exists:
                await conn.execute(f'CREATE DATABASE "{db_name}"')
        finally:
            await conn.close()

    asyncio.run(ensure())
    base = admin_uri.rsplit("/", 1)[0].replace("postgresql://", "postgresql+asyncpg://")
    url = f"{base}/{db_name}"
    cfg = AlembicConfig(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.upgrade(cfg, "head")
    return url


def dev_settings(database_url: str, data_dir: Path) -> Settings:
    base = Settings()
    if not base.is_local_like:
        raise SystemExit("The dev server only runs with PP_ENV=local")
    return base.model_copy(
        update={
            "database_url": database_url,
            "email_provider": "memory",
            "jwt_secret": SecretStr(dev_secret(data_dir, "jwt")),
            "pseudonymization_key": SecretStr(dev_secret(data_dir, "pseudonym")),
            "feature_flags": {**base.feature_flags, "generation.enabled": True},
            "log_json": False,
        }
    )


def build_dev_container(settings: Settings, data_dir: Path, base_url: str) -> Container:
    from fakeredis import FakeAsyncRedis

    engine = create_engine(settings)
    redis = FakeAsyncRedis(decode_responses=True)
    tasks = InlineTaskQueue()
    container = Container(
        settings=settings,
        engine=engine,
        sessionmaker=create_sessionmaker(engine),
        redis=redis,
        rate_limiter=RateLimiter(redis),
        storage=LocalObjectStorage(data_dir / "objects", base_url, dev_secret(data_dir, "storage")),
        email=InMemoryEmailSender(),
        tasks=tasks,
        social=JwksSocialTokenVerifier(settings),
        moderation=_build_moderation(settings),
        ai=_build_ai(settings),
    )
    tasks.container = container
    return container


def mailbox_router(outbox: InMemoryEmailSender) -> APIRouter:
    router = APIRouter(include_in_schema=False)

    @router.get("/dev-mailbox", response_class=HTMLResponse)
    async def mailbox() -> HTMLResponse:
        items = []
        for m in reversed(outbox.outbox[-50:]):
            body = html.escape(m.body_text)
            for word in m.body_text.split():
                if "://" in word:
                    link = html.escape(word, quote=True)
                    body = body.replace(link, f'<a href="{link}">{link}</a>')
            items.append(
                f"<h3>{html.escape(m.subject)}</h3><p>to {html.escape(m.to)}</p><pre>{body}</pre>"
            )
        content = "".join(items) or "<p>No emails yet.</p>"
        page = (
            '<meta name="viewport" content="width=device-width">'
            "<style>pre{white-space:pre-wrap;word-break:break-all}</style>"
            f"<h2>Dev mailbox</h2>{content}"
        )
        # Override the API's strict CSP only for this inline-styled, script-free page.
        return HTMLResponse(
            page,
            headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'"},
        )

    return router


def create_dev_app(container: Container) -> FastAPI:
    if not container.settings.is_local_like:
        raise RuntimeError("dev server is refused outside local/test")
    assert isinstance(container.storage, LocalObjectStorage)  # noqa: S101
    assert isinstance(container.email, InMemoryEmailSender)  # noqa: S101
    assert isinstance(container.tasks, InlineTaskQueue)  # noqa: S101
    tasks = container.tasks

    app = create_app(container.settings, container)
    app.include_router(storage_router(container.storage))
    app.include_router(mailbox_router(container.email))
    original = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(a: FastAPI) -> AsyncIterator[Any]:
        async with original(a) as state:
            await resume_interrupted(container)
            loop_task = asyncio.create_task(maintenance_loop(container))
            try:
                yield state
            finally:
                loop_task.cancel()
                with suppress(asyncio.CancelledError):
                    await loop_task
                await tasks.shutdown()
                await container.aclose()

    app.router.lifespan_context = lifespan
    return app


async def seed(container: Container) -> None:
    from app.cli import seed_legal_drafts
    from app.services.pose_library import seed_pose_templates

    async with container.sessionmaker() as db:
        await seed_legal_drafts(db, "https://legal.example.invalid")
        await seed_pose_templates(db)
    await container.engine.dispose()  # connections belong to this short-lived event loop
