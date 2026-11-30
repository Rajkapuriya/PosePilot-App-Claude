import enum
import uuid
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, SmallInteger
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps, UUIDPrimaryKey, str_enum


class CaptureMode(enum.StrEnum):
    UPLOAD = "upload"
    MANUAL = "manual"
    TIMER = "timer"
    AUTO = "auto"


class CapturedPhoto(UUIDPrimaryKey, Timestamps, Base):
    """A real photo the user took while trying a pose (never AI-generated)."""

    __tablename__ = "captured_photos"
    __table_args__ = (
        CheckConstraint("user_rating IS NULL OR user_rating BETWEEN 1 AND 5", name="rating_range"),
        Index("ix_captured_photos_owner", "owner_id", "id"),
    )

    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    media_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("media_assets.id", ondelete="CASCADE"), unique=True
    )
    generated_pose_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("generated_poses.id", ondelete="SET NULL")
    )
    template_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("pose_templates.id", ondelete="SET NULL")
    )
    capture_mode: Mapped[CaptureMode] = mapped_column(str_enum(CaptureMode, "capture_mode"))
    user_rating: Mapped[int | None] = mapped_column(SmallInteger)
    success: Mapped[bool | None]
    # Live-guidance alignment summary from the device (Phase 3); no images, no GPS.
    alignment: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default="{}")
