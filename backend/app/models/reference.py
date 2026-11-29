import enum
import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps, UUIDPrimaryKey, str_enum

MAX_IMAGES_PER_PROFILE = 6


class ReferenceRelationship(enum.StrEnum):
    SELF = "self"
    # Another adult who authorised the user; behind the `references.authorized_others` flag.
    AUTHORIZED_OTHER = "authorized_other"


class ReferenceImageRole(enum.StrEnum):
    SELFIE = "selfie"
    FULL_BODY = "full_body"
    OTHER = "other"


class ReferenceProfile(UUIDPrimaryKey, Timestamps, Base):
    """A set of photos of one person, used only to personalise that user's previews.

    No face embeddings or biometric templates are derived or stored (ADR-008).
    """

    __tablename__ = "reference_profiles"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    label: Mapped[str] = mapped_column(String(60))
    relationship: Mapped[ReferenceRelationship] = mapped_column(
        str_enum(ReferenceRelationship, "reference_relationship")
    )
    # The user attested the photos show themselves or an adult who authorised this use.
    authorization_attested_at: Mapped[datetime]


class ReferenceImage(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "reference_images"

    profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reference_profiles.id", ondelete="CASCADE"), index=True
    )
    media_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("media_assets.id", ondelete="CASCADE"), unique=True
    )
    role: Mapped[ReferenceImageRole] = mapped_column(
        str_enum(ReferenceImageRole, "reference_image_role")
    )
