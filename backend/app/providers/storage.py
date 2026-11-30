"""Private object storage port + S3-compatible adapter (AWS S3 / MinIO)."""

import asyncio
from dataclasses import dataclass
from typing import Any, Protocol

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from app.core.config import Settings


@dataclass(frozen=True, slots=True)
class PresignedUpload:
    url: str
    fields: dict[str, str]
    expires_in: int


@dataclass(frozen=True, slots=True)
class ObjectInfo:
    size: int
    content_type: str | None


class ObjectStorage(Protocol):
    def presign_upload(
        self, key: str, *, content_type: str, max_bytes: int, expires_in: int
    ) -> PresignedUpload: ...

    def presign_download(self, key: str, *, expires_in: int) -> str: ...

    async def head(self, key: str) -> ObjectInfo | None: ...

    async def get_bytes(self, key: str) -> bytes: ...

    async def put_bytes(self, key: str, data: bytes, *, content_type: str) -> None: ...

    async def delete(self, key: str) -> None: ...


class S3ObjectStorage:
    def __init__(self, settings: Settings, client: Any = None, public_client: Any = None) -> None:
        cfg = Config(signature_version="s3v4", s3={"addressing_style": "path"})
        self._bucket = settings.s3_bucket
        self._sse = settings.s3_sse
        self._kms_key = settings.s3_kms_key_id
        self._client: Any = client or boto3.client(
            "s3", region_name=settings.s3_region, endpoint_url=settings.s3_endpoint_url, config=cfg
        )
        # Presigned URLs must use the endpoint the *device* can reach (differs locally).
        self._public: Any = public_client or (
            boto3.client(
                "s3",
                region_name=settings.s3_region,
                endpoint_url=settings.s3_public_endpoint_url,
                config=cfg,
            )
            if settings.s3_public_endpoint_url
            else self._client
        )

    def _sse_args(self) -> dict[str, str]:
        args: dict[str, str] = {"ServerSideEncryption": self._sse}
        if self._sse == "aws:kms" and self._kms_key:
            args["SSEKMSKeyId"] = self._kms_key
        return args

    def presign_upload(
        self, key: str, *, content_type: str, max_bytes: int, expires_in: int
    ) -> PresignedUpload:
        fields = {"Content-Type": content_type, "x-amz-server-side-encryption": self._sse}
        conditions: list[Any] = [
            {"Content-Type": content_type},
            {"x-amz-server-side-encryption": self._sse},
            ["content-length-range", 1, max_bytes],
        ]
        result = self._public.generate_presigned_post(
            Bucket=self._bucket,
            Key=key,
            Fields=fields,
            Conditions=conditions,
            ExpiresIn=expires_in,
        )
        return PresignedUpload(
            url=result["url"], fields=dict(result["fields"]), expires_in=expires_in
        )

    def presign_download(self, key: str, *, expires_in: int) -> str:
        url: str = self._public.generate_presigned_url(
            "get_object", Params={"Bucket": self._bucket, "Key": key}, ExpiresIn=expires_in
        )
        return url

    async def head(self, key: str) -> ObjectInfo | None:
        try:
            resp = await asyncio.to_thread(self._client.head_object, Bucket=self._bucket, Key=key)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
                return None
            raise
        return ObjectInfo(size=int(resp["ContentLength"]), content_type=resp.get("ContentType"))

    async def get_bytes(self, key: str) -> bytes:
        resp = await asyncio.to_thread(self._client.get_object, Bucket=self._bucket, Key=key)
        body: bytes = await asyncio.to_thread(resp["Body"].read)
        return body

    async def put_bytes(self, key: str, data: bytes, *, content_type: str) -> None:
        await asyncio.to_thread(
            self._client.put_object,
            Bucket=self._bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
            **self._sse_args(),
        )

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self._client.delete_object, Bucket=self._bucket, Key=key)
