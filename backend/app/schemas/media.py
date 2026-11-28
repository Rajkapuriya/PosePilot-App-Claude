import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from app.models.media import MediaKind, MediaStatus
from app.schemas.common import ApiModel


class UploadUrlIn(ApiModel):
    kind: Literal["reference", "destination", "capture"]
    content_type: Literal["image/jpeg", "image/png", "image/webp", "image/heic"]
    byte_size: int = Field(gt=0)


class UploadUrlOut(ApiModel):
    media_id: uuid.UUID
    upload_url: str
    fields: dict[str, str]
    expires_in: int
    max_bytes: int


class ConfirmUploadIn(ApiModel):
    media_id: uuid.UUID


class MediaOut(ApiModel):
    id: uuid.UUID
    kind: MediaKind
    status: MediaStatus
    content_type: str | None
    width: int | None
    height: int | None
    byte_size: int | None
    quality_hints: list[str]
    rejection_code: str | None
    is_ai_generated: bool
    created_at: datetime
    download_url: str | None = None
    download_expires_in: int | None = None

    @classmethod
    def from_asset(cls, asset: Any, url: str | None = None, ttl: int | None = None) -> "MediaOut":
        return cls(
            id=asset.id,
            kind=asset.kind,
            status=asset.status,
            content_type=asset.content_type,
            width=asset.width,
            height=asset.height,
            byte_size=asset.byte_size,
            quality_hints=list((asset.quality or {}).get("hints", [])),
            rejection_code=asset.rejection_code,
            is_ai_generated=asset.is_ai_generated,
            created_at=asset.created_at,
            download_url=url,
            download_expires_in=ttl if url else None,
        )
