import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps, UUIDPrimaryKey, str_enum


class MediaKind(enum.StrEnum):
    REFERENCE = "reference"
    DESTINATION = "destination"
    CAPTURE = "capture"
    GENERATED = "generated"
    EXPORT = "export"


# Kinds a client may upload directly. Generated/export assets are server-produced only.
CLIENT_UPLOADABLE_KINDS = frozenset({MediaKind.REFERENCE, MediaKind.DESTINATION, MediaKind.CAPTURE})


class MediaStatus(enum.StrEnum):
    PENDING_UPLOAD = "pending_upload"
    PROCESSING = "processing"
    READY = "ready"
    REJECTED = "rejected"
    DELETED = "deleted"


class MediaAsset(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "media_assets"
    __table_args__ = (Index("ix_media_assets_owner_kind", "owner_id", "kind", "created_at"),)

    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[MediaKind] = mapped_column(str_enum(MediaKind, "media_kind"))
    status: Mapped[MediaStatus] = mapped_column(
        str_enum(MediaStatus, "media_status"), default=MediaStatus.PENDING_UPLOAD
    )
    storage_key: Mapped[str] = mapped_column(String(512), unique=True)
    declared_content_type: Mapped[str] = mapped_column(String(64))
    content_type: Mapped[str | None] = mapped_column(String(64))
    byte_size: Mapped[int | None] = mapped_column(BigInteger)
    width: Mapped[int | None]
    height: Mapped[int | None]
    sha256: Mapped[str | None] = mapped_column(String(64))
    quality: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default="{}")
    moderation: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default="{}")
    rejection_code: Mapped[str | None] = mapped_column(String(48))
    is_ai_generated: Mapped[bool] = mapped_column(default=False)
    processed_at: Mapped[datetime | None]
    deleted_at: Mapped[datetime | None]
