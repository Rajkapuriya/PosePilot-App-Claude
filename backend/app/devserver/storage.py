"""Local-file object storage for the Docker-free dev server.

Mirrors the S3 contract the app relies on: presigned POST bound to key, content type, size and
expiry, and short-lived signed GET URLs. URLs are HMAC-signed, so unguessable and expiring.
Local development only; never wired into the production container.
"""

import asyncio
import hashlib
import hmac
import re
import time
from pathlib import Path
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Request, Response
from starlette.datastructures import UploadFile

from app.providers.storage import ObjectInfo, PresignedUpload

# users/<uuid>/<kind>/<uuid> exactly as produced by media_service.storage_key (no traversal).
_KEY = re.compile(r"^users/[0-9a-f-]{36}/[a-z_]{1,20}/[0-9a-f-]{36}$")
_FORM_OVERHEAD = 64 * 1024


class LocalObjectStorage:
    def __init__(self, root: Path, base_url: str, secret: str) -> None:
        self._root = root
        self._base = base_url.rstrip("/")
        self._secret = secret.encode()
        root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        if not _KEY.match(key):
            raise ValueError("invalid storage key")
        return self._root / key

    def sign(self, *parts: str | int) -> str:
        message = "\n".join(str(p) for p in parts).encode()
        return hmac.new(self._secret, message, hashlib.sha256).hexdigest()

    def verify(self, signature: str, expires: int, *parts: str | int) -> bool:
        expected = self.sign(*parts, expires)
        return hmac.compare_digest(expected, signature) and expires > time.time()

    # ---- ObjectStorage port
    def presign_upload(
        self, key: str, *, content_type: str, max_bytes: int, expires_in: int
    ) -> PresignedUpload:
        self._path(key)
        expires = int(time.time()) + expires_in
        fields = {
            "key": key,
            "Content-Type": content_type,
            "max_bytes": str(max_bytes),
            "expires": str(expires),
            "signature": self.sign("PUT", key, content_type, max_bytes, expires),
        }
        return PresignedUpload(
            url=f"{self._base}/dev-storage/upload", fields=fields, expires_in=expires_in
        )

    def presign_download(self, key: str, *, expires_in: int) -> str:
        self._path(key)
        expires = int(time.time()) + expires_in
        query = {"key": key, "expires": expires, "signature": self.sign("GET", key, expires)}
        return f"{self._base}/dev-storage/object?{urlencode(query)}"

    async def head(self, key: str) -> ObjectInfo | None:
        path = self._path(key)
        if not path.is_file():
            return None
        return ObjectInfo(size=path.stat().st_size, content_type=None)

    async def get_bytes(self, key: str) -> bytes:
        return await asyncio.to_thread(self._path(key).read_bytes)

    async def put_bytes(self, key: str, data: bytes, *, content_type: str) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(path.write_bytes, data)

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self._path(key).unlink, missing_ok=True)


def storage_router(storage: LocalObjectStorage) -> APIRouter:
    router = APIRouter(prefix="/dev-storage", include_in_schema=False)

    @router.post("/upload", status_code=204)
    async def upload(request: Request) -> Response:
        declared = int(request.headers.get("content-length") or 0)
        form = await request.form(max_files=1, max_fields=10)
        key, content_type = str(form.get("key", "")), str(form.get("Content-Type", ""))
        try:
            max_bytes, expires = int(str(form.get("max_bytes"))), int(str(form.get("expires")))
        except ValueError:
            raise HTTPException(403) from None
        signature = str(form.get("signature", ""))
        if not storage.verify(signature, expires, "PUT", key, content_type, max_bytes):
            raise HTTPException(403)
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise HTTPException(400)
        if declared > max_bytes + _FORM_OVERHEAD:
            raise HTTPException(413)
        data = await file.read(max_bytes + 1)
        if not data or len(data) > max_bytes:
            raise HTTPException(413)
        await storage.put_bytes(key, data, content_type=content_type)
        return Response(status_code=204)

    @router.get("/object")
    async def download(key: str, expires: int, signature: str) -> Response:
        if not storage.verify(signature, expires, "GET", key):
            raise HTTPException(403)
        if await storage.head(key) is None:
            raise HTTPException(404)
        data = await storage.get_bytes(key)
        # Served objects are our own sanitised JPEGs; nosniff stops anything else rendering.
        return Response(
            data,
            media_type="image/jpeg",
            headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
        )

    return router
