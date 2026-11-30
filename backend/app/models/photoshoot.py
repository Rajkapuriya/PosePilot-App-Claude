import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Column, ForeignKey, Index, String, Table, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps, UUIDPrimaryKey, str_enum
from app.models.pose import Difficulty, Orientation, PoseCategory, Posture

photoshoot_reference_profiles = Table(
    "photoshoot_reference_profiles",
    Base.metadata,
    Column(
        "session_id",
        ForeignKey("photoshoot_sessions.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "profile_id",
        ForeignKey("reference_profiles.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class PhotoshootSession(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "photoshoot_sessions"
    __table_args__ = (Index("ix_photoshoot_sessions_owner", "owner_id", "id"),)

    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    destination_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("destinations.id", ondelete="SET NULL")
    )
    participants: Mapped[int] = mapped_column(default=1)
    style: Mapped[str] = mapped_column(String(32))
    category: Mapped[PoseCategory | None] = mapped_column(str_enum(PoseCategory, "pose_category"))
    posture: Mapped[Posture | None] = mapped_column(str_enum(Posture, "posture"))
    max_difficulty: Mapped[Difficulty] = mapped_column(
        str_enum(Difficulty, "difficulty"), default=Difficulty.HARD
    )
    orientation: Mapped[Orientation] = mapped_column(
        str_enum(Orientation, "orientation"), default=Orientation.PORTRAIT
    )
    accessibility_tags: Mapped[list[str]] = mapped_column(ARRAY(String(32)), default=list)
    outfit_note: Mapped[str | None] = mapped_column(String(120))
    requested_count: Mapped[int] = mapped_column(default=4)


class JobStatus(enum.StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


TERMINAL_JOB_STATUSES = frozenset({JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED})


class JobStage(enum.StrEnum):
    QUEUED = "queued"
    VALIDATING = "validating"
    RENDERING = "rendering"
    DONE = "done"


class GenerationJob(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "generation_jobs"
    __table_args__ = (
        UniqueConstraint("owner_id", "idempotency_key"),
        Index("ix_generation_jobs_status_updated", "status", "updated_at"),
    )

    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("photoshoot_sessions.id", ondelete="CASCADE"), index=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(64))
    status: Mapped[JobStatus] = mapped_column(
        str_enum(JobStatus, "job_status"), default=JobStatus.QUEUED
    )
    stage: Mapped[JobStage] = mapped_column(
        str_enum(JobStage, "job_stage"), default=JobStage.QUEUED
    )
    requested_count: Mapped[int]
    delivered_count: Mapped[int] = mapped_column(default=0)
    failed_count: Mapped[int] = mapped_column(default=0)
    credits_reserved: Mapped[int] = mapped_column(default=0)
    provider: Mapped[str] = mapped_column(String(32))
    error_code: Mapped[str | None] = mapped_column(String(48))
    cancel_requested_at: Mapped[datetime | None]
    started_at: Mapped[datetime | None]
    heartbeat_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]
    run_attempts: Mapped[int] = mapped_column(default=0)


class PoseStatus(enum.StrEnum):
    QUEUED = "queued"
    RENDERING = "rendering"
    DELIVERED = "delivered"
    FAILED = "failed"
    CANCELLED = "cancelled"


TERMINAL_POSE_STATUSES = frozenset({PoseStatus.DELIVERED, PoseStatus.FAILED, PoseStatus.CANCELLED})


class CreditState(enum.StrEnum):
    RESERVED = "reserved"
    SETTLED = "settled"
    RELEASED = "released"


class GeneratedPose(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "generated_poses"
    __table_args__ = (Index("ix_generated_poses_owner", "owner_id", "status", "id"),)

    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("generation_jobs.id", ondelete="CASCADE"), index=True
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    template_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("pose_templates.id", ondelete="SET NULL")
    )
    media_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("media_assets.id", ondelete="SET NULL")
    )
    position: Mapped[int]
    status: Mapped[PoseStatus] = mapped_column(
        str_enum(PoseStatus, "pose_status"), default=PoseStatus.QUEUED
    )
    credit_state: Mapped[CreditState] = mapped_column(
        str_enum(CreditState, "credit_state"), default=CreditState.RESERVED
    )
    attempt_count: Mapped[int] = mapped_column(default=0)
    error_code: Mapped[str | None] = mapped_column(String(48))
    provider: Mapped[str | None] = mapped_column(String(32))
    model: Mapped[str | None] = mapped_column(String(64))
    quality: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default="{}")
    target_keypoints: Mapped[dict[str, Any] | None]
    delivered_at: Mapped[datetime | None]


class PoseInstruction(UUIDPrimaryKey, Timestamps, Base):
    """Schema-validated instructions (app.schemas.ai.PoseInstructionsContent)."""

    __tablename__ = "pose_instructions"

    pose_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("generated_poses.id", ondelete="CASCADE"), unique=True
    )
    locale: Mapped[str] = mapped_column(String(16))
    schema_version: Mapped[str] = mapped_column(String(8))
    provider: Mapped[str] = mapped_column(String(32))
    content: Mapped[dict[str, Any]]
