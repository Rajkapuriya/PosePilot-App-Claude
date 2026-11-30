import io
import uuid
from typing import Any

import boto3
from httpx import AsyncClient
from PIL import Image

from app.core.container import Container
from app.models.media import MediaStatus
from app.providers.moderation import MockModerationService
from app.providers.tasks import RecordingTaskQueue
from app.services.media_service import VALIDATE_TASK, process_uploaded_media
from tests.conftest import API, BUCKET, bearer, member


def jpeg_with_gps(size: tuple[int, int] = (1200, 1600)) -> bytes:
    img = Image.new("RGB", size, (120, 150, 180))
    for x in range(0, size[0], 40):  # add edges so it isn't flagged as blurry
        for y in range(size[1]):
            img.putpixel((x, y), (10, 10, 10))
    exif = Image.Exif()
    exif[0x0110] = "SecretPhone 9"  # Model
    exif[0x8825] = {1: "N", 2: (19.0, 4.0, 0.0)}  # GPS IFD
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


def s3() -> Any:
    return boto3.client("s3", region_name="us-east-1")


async def _upload(
    client: AsyncClient, token: str, data: bytes, content_type: str = "image/jpeg"
) -> str:
    resp = await client.post(
        f"{API}/media/upload-url",
        json={"kind": "reference", "content_type": content_type, "byte_size": len(data)},
        headers=bearer(token),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["fields"]["Content-Type"] == content_type
    assert body["fields"]["x-amz-server-side-encryption"] == "AES256"
    # Simulate the device POSTing to S3 (moto intercepts boto calls, not raw HTTP).
    s3().put_object(Bucket=BUCKET, Key=body["fields"]["key"], Body=data, ContentType=content_type)
    media_id: str = body["media_id"]
    return media_id


async def _confirm_and_process(
    client: AsyncClient, container: Container, token: str, media_id: str
) -> MediaStatus:
    resp = await client.post(
        f"{API}/media/confirm-upload", json={"media_id": media_id}, headers=bearer(token)
    )
    assert resp.status_code == 202, resp.text
    assert isinstance(container.tasks, RecordingTaskQueue)
    assert (VALIDATE_TASK, {"media_id": media_id}) in container.tasks.tasks
    async with container.sessionmaker() as db:
        return await process_uploaded_media(
            db, container.settings, container.storage, container.moderation, uuid.UUID(media_id)
        )


async def test_upload_validate_strips_metadata_and_signs_download(
    client: AsyncClient, container: Container
) -> None:
    tokens = await member(client)
    token = tokens["access_token"]
    media_id = await _upload(client, token, jpeg_with_gps())
    assert await _confirm_and_process(client, container, token, media_id) is MediaStatus.READY

    resp = await client.get(f"{API}/media/{media_id}", headers=bearer(token))
    body = resp.json()
    assert body["status"] == "ready"
    assert body["width"] == 1200 and body["height"] == 1600
    assert body["download_url"] and "X-Amz-Signature" in body["download_url"]
    assert body["download_expires_in"] == container.settings.presign_download_ttl_seconds

    key = f"users/{tokens['user']['id']}/reference/{media_id}"
    stored = s3().get_object(Bucket=BUCKET, Key=key)["Body"].read()
    with Image.open(io.BytesIO(stored)) as img:
        assert len(img.getexif()) == 0
    assert b"SecretPhone" not in stored

    # Confirm is idempotent.
    again = await client.post(
        f"{API}/media/confirm-upload", json={"media_id": media_id}, headers=bearer(token)
    )
    assert again.status_code == 202


async def test_confirm_without_upload(client: AsyncClient) -> None:
    tokens = await member(client)
    h = bearer(tokens["access_token"])
    resp = await client.post(
        f"{API}/media/upload-url",
        json={"kind": "destination", "content_type": "image/png", "byte_size": 10},
        headers=h,
    )
    media_id = resp.json()["media_id"]
    resp = await client.post(f"{API}/media/confirm-upload", json={"media_id": media_id}, headers=h)
    assert resp.status_code == 409 and resp.json()["code"] == "MEDIA_NOT_UPLOADED"


async def test_object_level_authorization(client: AsyncClient, container: Container) -> None:
    owner = await member(client, "owner@example.com")
    other = await member(client, "other@example.com")
    media_id = await _upload(client, owner["access_token"], jpeg_with_gps())
    oh = bearer(other["access_token"])
    assert (await client.get(f"{API}/media/{media_id}", headers=oh)).status_code == 404
    assert (await client.delete(f"{API}/media/{media_id}", headers=oh)).status_code == 404
    confirm = await client.post(
        f"{API}/media/confirm-upload", json={"media_id": media_id}, headers=oh
    )
    assert confirm.status_code == 404


async def test_rejects_spoofed_file_type(client: AsyncClient, container: Container) -> None:
    tokens = await member(client)
    token = tokens["access_token"]
    media_id = await _upload(client, token, b"<?php system($_GET['c']); ?>" * 10)
    assert await _confirm_and_process(client, container, token, media_id) is MediaStatus.REJECTED
    body = (await client.get(f"{API}/media/{media_id}", headers=bearer(token))).json()
    assert body["rejection_code"] == "unsupported_type"
    assert body["download_url"] is None


async def test_rejects_too_small_and_pixel_bombs(client: AsyncClient, container: Container) -> None:
    tokens = await member(client)
    token = tokens["access_token"]
    small = io.BytesIO()
    Image.new("RGB", (300, 300)).save(small, format="PNG")
    sid = await _upload(client, token, small.getvalue(), "image/png")
    assert await _confirm_and_process(client, container, token, sid) is MediaStatus.REJECTED

    bomb = io.BytesIO()
    Image.new("1", (12000, 12000)).save(bomb, format="PNG")  # 144 MP, tiny on disk
    bid = await _upload(client, token, bomb.getvalue(), "image/png")
    assert await _confirm_and_process(client, container, token, bid) is MediaStatus.REJECTED
    codes = [
        (await client.get(f"{API}/media/{i}", headers=bearer(token))).json()["rejection_code"]
        for i in (sid, bid)
    ]
    assert codes == ["too_small", "too_many_pixels"]


async def test_declared_size_limit(client: AsyncClient, container: Container) -> None:
    tokens = await member(client)
    resp = await client.post(
        f"{API}/media/upload-url",
        json={
            "kind": "reference",
            "content_type": "image/jpeg",
            "byte_size": container.settings.max_upload_bytes + 1,
        },
        headers=bearer(tokens["access_token"]),
    )
    assert resp.status_code == 413


async def test_server_only_kinds_cannot_be_uploaded(client: AsyncClient) -> None:
    tokens = await member(client)
    resp = await client.post(
        f"{API}/media/upload-url",
        json={"kind": "generated", "content_type": "image/jpeg", "byte_size": 10},
        headers=bearer(tokens["access_token"]),
    )
    assert resp.status_code == 422


async def test_moderation_rejection(client: AsyncClient, container: Container) -> None:
    tokens = await member(client)
    token = tokens["access_token"]
    data = jpeg_with_gps()
    assert isinstance(container.moderation, MockModerationService)
    # Block whatever the sanitiser will produce for this input.
    from app.utils.images import sanitize_image

    sanitized = sanitize_image(data, max_pixels=50_000_000, max_dimension=4096, min_short_side=512)
    import hashlib

    container.moderation._blocked.add(hashlib.sha256(sanitized.data).hexdigest())
    media_id = await _upload(client, token, data)
    assert await _confirm_and_process(client, container, token, media_id) is MediaStatus.REJECTED


async def test_delete_removes_object(client: AsyncClient, container: Container) -> None:
    tokens = await member(client)
    token = tokens["access_token"]
    media_id = await _upload(client, token, jpeg_with_gps())
    await _confirm_and_process(client, container, token, media_id)
    resp = await client.delete(f"{API}/media/{media_id}", headers=bearer(token))
    assert resp.status_code == 204
    key = f"users/{tokens['user']['id']}/reference/{media_id}"
    listed = s3().list_objects_v2(Bucket=BUCKET, Prefix=key)
    assert listed.get("KeyCount", 0) == 0
    assert (await client.get(f"{API}/media/{media_id}", headers=bearer(token))).status_code == 404
