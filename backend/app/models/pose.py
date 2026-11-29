import enum
import uuid
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps, UUIDPrimaryKey, str_enum


class PoseCategory(enum.StrEnum):
    PORTRAIT = "portrait"
    TRAVEL = "travel"
    CANDID = "candid"
    LANDMARK = "landmark"
    COUPLE = "couple"
    ACTION = "action"
    RELAXED = "relaxed"


class Posture(enum.StrEnum):
    STANDING = "standing"
    SEATED = "seated"
    LEANING = "leaning"
    WALKING = "walking"


class Difficulty(enum.StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


DIFFICULTY_RANK = {Difficulty.EASY: 0, Difficulty.MEDIUM: 1, Difficulty.HARD: 2}


class Orientation(enum.StrEnum):
    PORTRAIT = "portrait"
    LANDSCAPE = "landscape"
    ANY = "any"


class PoseTemplate(UUIDPrimaryKey, Timestamps, Base):
    """Original, PosePilot-authored pose (see app/data/pose_templates.py; licence tracked)."""

    __tablename__ = "pose_templates"
    __table_args__ = (
        Index("ix_pose_templates_environment_tags", "environment_tags", postgresql_using="gin"),
        Index("ix_pose_templates_accessibility_tags", "accessibility_tags", postgresql_using="gin"),
    )

    slug: Mapped[str] = mapped_column(String(64), unique=True)
    title: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(String(280))
    category: Mapped[PoseCategory] = mapped_column(str_enum(PoseCategory, "pose_category"))
    posture: Mapped[Posture] = mapped_column(str_enum(Posture, "posture"))
    difficulty: Mapped[Difficulty] = mapped_column(str_enum(Difficulty, "difficulty"))
    orientation: Mapped[Orientation] = mapped_column(str_enum(Orientation, "orientation"))
    participants_min: Mapped[int] = mapped_column(default=1)
    participants_max: Mapped[int] = mapped_column(default=1)
    environment_tags: Mapped[list[str]] = mapped_column(ARRAY(String(32)), default=list)
    style_tags: Mapped[list[str]] = mapped_column(ARRAY(String(32)), default=list)
    accessibility_tags: Mapped[list[str]] = mapped_column(ARRAY(String(32)), default=list)
    safety_tags: Mapped[list[str]] = mapped_column(ARRAY(String(32)), default=list)
    setup_minutes: Mapped[int] = mapped_column(default=2)
    # {"format": "coco17", "people": [[[x, y], ... 17 points]]}, normalised 0..1, y down.
    target_keypoints: Mapped[dict[str, Any]]
    # Authored guidance: {"subject_steps": [...], "photographer_steps": [...], ...}
    guidance: Mapped[dict[str, Any]]
    asset_licence: Mapped[str] = mapped_column(String(64))
    sort_order: Mapped[int] = mapped_column(default=0)
    active: Mapped[bool] = mapped_column(default=True)


class FavoritePose(UUIDPrimaryKey, Timestamps, Base):
    """A saved generated pose *or* a saved library template (exactly one is set)."""

    __tablename__ = "favorite_poses"
    __table_args__ = (
        CheckConstraint(
            "(generated_pose_id IS NULL) <> (template_id IS NULL)", name="exactly_one_target"
        ),
        Index(
            "uq_favorite_poses_user_generated",
            "user_id",
            "generated_pose_id",
            unique=True,
            postgresql_where=text("generated_pose_id IS NOT NULL"),
        ),
        Index(
            "uq_favorite_poses_user_template",
            "user_id",
            "template_id",
            unique=True,
            postgresql_where=text("template_id IS NOT NULL"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    generated_pose_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("generated_poses.id", ondelete="CASCADE")
    )
    template_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("pose_templates.id", ondelete="CASCADE")
    )
