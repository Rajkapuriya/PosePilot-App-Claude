"""Helpers for Phase 2 tests: verified members, ready uploads and draining queued tasks."""

import io
import uuid
from typing import Any

import boto3
from httpx import AsyncClient
from PIL import Image
from sqlalchemy import update

from app.core.container import Container
from app.core.ids import utcnow
from app.models.user import User
from app.providers.tasks import RecordingTaskQueue
from app.services.destination_service import ANALYZE_TASK, run_scene_analysis
from app.services.generation_worker import GenerationRunner, PipelineDeps
from app.services.media_service import VALIDATE_TASK, process_uploaded_media
from app.services.photoshoot_service import GENERATE_TASK
from tests.conftest import API, BUCKET, bearer, grant, register

STUDIO_PURPOSES = ("terms_of_service", "privacy_policy", "image_processing", "ai_generation")


def photo(
    size: tuple[int, int] = (900, 1200), color: tuple[int, int, int] = (110, 140, 170)
) -> bytes:
    img = Image.new("RGB", size, color)
    for x in range(0, size[0], 30):  # texture so it isn't flagged as blurry/flat
        for y in range(0, size[1], 2):
            img.putpixel((x, y), (20, 20, 20))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


async def studio_member(
    client: AsyncClient,
    container: Container,
    email: str = "ana@example.com",
    *,
    verified: bool = True,
) -> str:
    tokens = await register(client, email)
    token: str = tokens["access_token"]
    await grant(client, token, *STUDIO_PURPOSES)
    if verified:
        async with container.sessionmaker() as db:
            await db.execute(
                update(User).where(User.email == email).values(email_verified_at=utcnow())
            )
            await db.commit()
    return token


async def upload(
    client: AsyncClient, container: Container, token: str, kind: str, *, process: bool = True
) -> str:
    data = photo()
    resp = await client.post(
        f"{API}/media/upload-url",
        json={"kind": kind, "content_type": "image/jpeg", "byte_size": len(data)},
        headers=bearer(token),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    boto3.client("s3", region_name="us-east-1").put_object(
        Bucket=BUCKET, Key=body["fields"]["key"], Body=data, ContentType="image/jpeg"
    )
    media_id: str = body["media_id"]
    resp = await client.post(
        f"{API}/media/confirm-upload", json={"media_id": media_id}, headers=bearer(token)
    )
    assert resp.status_code == 202, resp.text
    if process:
        await drain(container, only={VALIDATE_TASK})
    return media_id


async def drain(container: Container, only: set[str] | None = None) -> list[Any]:
    """Run queued tasks in FIFO order (like a worker would). Returns their results."""
    assert isinstance(container.tasks, RecordingTaskQueue)
    results: list[Any] = []
    pending = list(container.tasks.tasks)
    container.tasks.tasks.clear()
    for name, kwargs in pending:
        if only is not None and name not in only:
            container.tasks.tasks.append((name, kwargs))
            continue
        async with container.sessionmaker() as db:
            if name == VALIDATE_TASK:
                results.append(
                    await process_uploaded_media(
                        db, container.settings, container.storage, container.moderation,
                        uuid.UUID(kwargs["media_id"]),
                    )
                )  # fmt: skip
            elif name == ANALYZE_TASK:
                results.append(
                    await run_scene_analysis(
                        db, container.storage, container.ai, uuid.UUID(kwargs["destination_id"])
                    )
                )
            elif name == GENERATE_TASK:
                results.append(await run_job(container, kwargs["job_id"]))
            else:
                raise AssertionError(f"unexpected task {name}")
    return results


async def run_job(container: Container, job_id: str) -> Any:
    deps = PipelineDeps(
        settings=container.settings,
        storage=container.storage,
        moderation=container.moderation,
        ai=container.ai,
        retry_backoff_seconds=0,
    )
    async with container.sessionmaker() as db:
        return await GenerationRunner(db, deps).run(uuid.UUID(job_id))


async def ready_photoshoot(
    client: AsyncClient, container: Container, token: str, **overrides: Any
) -> dict[str, Any]:
    """Reference profile with a checked photo + analysed destination + photoshoot."""
    h = bearer(token)
    profile = (
        await client.post(
            f"{API}/reference-profiles",
            json={"label": "Me", "confirm_authorized": True},
            headers=h,
        )
    ).json()
    ref_media = await upload(client, container, token, "reference")
    resp = await client.post(
        f"{API}/reference-profiles/{profile['id']}/images",
        json={"media_id": ref_media, "role": "selfie"},
        headers=h,
    )
    assert resp.status_code == 201, resp.text
    dest_media = await upload(client, container, token, "destination")
    dest = (
        await client.post(f"{API}/destinations", json={"media_id": dest_media}, headers=h)
    ).json()
    resp = await client.post(f"{API}/destinations/{dest['id']}/analyze", headers=h)
    assert resp.status_code == 202, resp.text
    await drain(container, only={ANALYZE_TASK})
    body = {"destination_id": dest["id"], "reference_profile_ids": [profile["id"]], **overrides}
    resp = await client.post(f"{API}/photoshoots", json=body, headers=h)
    assert resp.status_code == 201, resp.text
    shoot: dict[str, Any] = resp.json()
    return shoot


async def generate(
    client: AsyncClient, token: str, session_id: str, key: str = "key-0001-abcdef"
) -> Any:
    return await client.post(
        f"{API}/photoshoots/{session_id}/generate",
        headers={**bearer(token), "Idempotency-Key": key},
    )
