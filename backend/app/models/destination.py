import enum
import uuid
from typing import Any

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps, UUIDPrimaryKey, str_enum


class AnalysisStatus(enum.StrEnum):
    NONE = "none"
    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"


class Destination(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "destinations"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    media_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("media_assets.id", ondelete="CASCADE"), unique=True
    )
    name: Mapped[str | None] = mapped_column(String(80))
    analysis_status: Mapped[AnalysisStatus] = mapped_column(
        str_enum(AnalysisStatus, "analysis_status"), default=AnalysisStatus.NONE
    )
    analysis_error: Mapped[str | None] = mapped_column(String(48))


class SceneAnalysis(UUIDPrimaryKey, Timestamps, Base):
    """Validated scene-analyser output (schema: app.schemas.ai.SceneAnalysisResult)."""

    __tablename__ = "scene_analyses"

    destination_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("destinations.id", ondelete="CASCADE"), unique=True
    )
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(64))
    schema_version: Mapped[str] = mapped_column(String(8))
    result: Mapped[dict[str, Any]]
