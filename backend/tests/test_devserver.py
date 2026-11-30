"""Docker-free dev server: storage security, in-process tasks, restart recovery, guards."""

import time
import uuid
from collections.abc import AsyncIterator
from dataclasses import replace
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.container import Container
from app.devserver.server import create_dev_app
from app.devserver.storage import LocalObjectStorage
from app.devserver.tasks import InlineTaskQueue, resume_interrupted
from app.models.media import MediaStatus
from app.providers.email import EmailMessage, InMemoryEmailSender
from tests.conftest import API, bearer
from tests.studio_helpers import photo, studio_member

KEY = f"users/{uuid.uuid4()}/reference/{uuid.uuid4()}"


@pytest.fixture
def dev(container: Container, tmp_path: Path) -> Container:
    tasks = InlineTaskQueue()
    c = replace(
        container,
        storage=LocalObjectStorage(tmp_path / "objects", "http://test", "unit-secret"),
        email=InMemoryEmailSender(),
        tasks=tasks,
    )
    tasks.container = c
    return c


@pytest.fixture
async def dev_client(dev: Container) -> AsyncIterator[AsyncClient]:
    app = create_dev_app(dev)
    app.state.container = dev  # ASGITransport does not run lifespan
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


def storage_of(dev: Container) -> LocalObjectStorage:
    assert isinstance(dev.storage, LocalObjectStorage)
    return dev.storage


async def post(client: AsyncClient, fields: dict[str, str], data: bytes) -> int:
    resp = await client.post(
        "/dev-storage/upload", data=fields, files={"file": ("u.jpg", data, "image/jpeg")}
    )
    return resp.status_code


async def test_presigned_upload_is_bound_to_key_type_size_and_time(
    dev: Container, dev_client: AsyncClient
) -> None:
    s = storage_of(dev)
    fields = s.presign_upload(KEY, content_type="image/jpeg", max_bytes=100, expires_in=60).fields
    assert await post(dev_client, {**fields, "key": KEY[:-1] + "0"}, b"x") == 403
    assert await post(dev_client, {**fields, "max_bytes": "999999"}, b"x") == 403
    assert await post(dev_client, {**fields, "Content-Type": "text/html"}, b"x") == 403
    assert await post(dev_client, {**fields, "expires": "9999999999"}, b"x") == 403
    assert await post(dev_client, fields, b"x" * 101) == 413
    assert await post(dev_client, fields, b"ok") == 204
    assert await s.get_bytes(KEY) == b"ok"
    old = s.presign_upload(KEY, content_type="image/jpeg", max_bytes=9, expires_in=-1).fields
    assert await post(dev_client, old, b"x") == 403


async def test_download_links_are_signed_and_expire(
    dev: Container, dev_client: AsyncClient
) -> None:
    s = storage_of(dev)
    await s.put_bytes(KEY, b"data", content_type="image/jpeg")
    url = s.presign_download(KEY, expires_in=60)
    ok = await dev_client.get(url)
    assert ok.status_code == 200 and ok.headers["cache-control"] == "private, no-store"
    assert (await dev_client.get(url[:-4] + "0000")).status_code == 403
    assert (await dev_client.get(s.presign_download(KEY, expires_in=-1))).status_code == 403
    # An upload signature can't be replayed as a download signature.
    expires = int(time.time()) + 60
    sig = s.sign("PUT", KEY, expires)
    replay = f"/dev-storage/object?key={KEY}&expires={expires}&signature={sig}"
    assert (await dev_client.get(replay)).status_code == 403
    await s.delete(KEY)
    assert (await dev_client.get(url)).status_code == 404


@pytest.mark.parametrize("key", ["../../etc/passwd", "users/../x", "C:\\x", "users/a/b/c", ""])
def test_path_traversal_is_refused(dev: Container, key: str) -> None:
    with pytest.raises(ValueError, match="invalid storage key"):
        storage_of(dev).presign_download(key, expires_in=60)


async def test_upload_is_validated_in_process(dev: Container, dev_client: AsyncClient) -> None:
    token = await studio_member(dev_client, dev)
    data = photo()
    body = {"kind": "reference", "content_type": "image/jpeg", "byte_size": len(data)}
    up = (await dev_client.post(f"{API}/media/upload-url", json=body, headers=bearer(token))).json()
    assert await post(dev_client, up["fields"], data) == 204
    await dev_client.post(
        f"{API}/media/confirm-upload", json={"media_id": up["media_id"]}, headers=bearer(token)
    )
    assert isinstance(dev.tasks, InlineTaskQueue)
    await dev.tasks.drain()
    media = await dev_client.get(f"{API}/media/{up['media_id']}", headers=bearer(token))
    assert media.json()["status"] == MediaStatus.READY.value
    assert (await dev_client.get(media.json()["download_url"])).status_code == 200


async def test_interrupted_work_resumes_after_restart(
    dev: Container, dev_client: AsyncClient
) -> None:
    token = await studio_member(dev_client, dev)
    data = photo()
    body = {"kind": "reference", "content_type": "image/jpeg", "byte_size": len(data)}
    up = (await dev_client.post(f"{API}/media/upload-url", json=body, headers=bearer(token))).json()
    await post(dev_client, up["fields"], data)
    await dev_client.post(
        f"{API}/media/confirm-upload", json={"media_id": up["media_id"]}, headers=bearer(token)
    )
    assert isinstance(dev.tasks, InlineTaskQueue)
    await dev.tasks.shutdown()  # the process dies before validation ran
    assert await resume_interrupted(dev) == 1
    await dev.tasks.drain()
    media = await dev_client.get(f"{API}/media/{up['media_id']}", headers=bearer(token))
    assert media.json()["status"] == MediaStatus.READY.value


async def test_mailbox_escapes_content(dev: Container, dev_client: AsyncClient) -> None:
    await dev.email.send(
        EmailMessage("a@example.com", "<script>x</script>", "Open posepilot://v?t=1&x=2", "t")
    )
    page = await dev_client.get("/dev-mailbox")
    assert "<script>" not in page.text
    assert 'href="posepilot://v?t=1&amp;x=2"' in page.text
    assert "default-src 'none'" in page.headers["content-security-policy"]


def test_refused_outside_local(dev: Container) -> None:
    c = replace(dev, settings=dev.settings.model_copy(update={"env": "production"}))
    with pytest.raises(RuntimeError, match="refused"):
        create_dev_app(c)
