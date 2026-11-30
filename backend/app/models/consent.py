import enum
import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.ids import utcnow
from app.models.base import Base, UUIDPrimaryKey, str_enum


class LegalDocType(enum.StrEnum):
    TERMS = "terms"
    PRIVACY = "privacy"
    IMAGE_CONSENT_NOTICE = "image_consent_notice"
    AI_USAGE_POLICY = "ai_usage_policy"
    ACCEPTABLE_USE = "acceptable_use"
    BILLING_POLICY = "billing_policy"
    REFUND_POLICY = "refund_policy"
    RETENTION_POLICY = "retention_policy"
    COPYRIGHT_POLICY = "copyright_policy"


class ConsentPurpose(enum.StrEnum):
    TERMS_OF_SERVICE = "terms_of_service"
    PRIVACY_POLICY = "privacy_policy"
    IMAGE_PROCESSING = "image_processing"
    AI_GENERATION = "ai_generation"
    ANALYTICS = "analytics"
    MARKETING = "marketing"
    RESEARCH = "research"


# Purposes that must be backed by acceptance of a specific legal document version.
PURPOSE_DOCUMENT: dict[ConsentPurpose, LegalDocType] = {
    ConsentPurpose.TERMS_OF_SERVICE: LegalDocType.TERMS,
    ConsentPurpose.PRIVACY_POLICY: LegalDocType.PRIVACY,
    ConsentPurpose.IMAGE_PROCESSING: LegalDocType.IMAGE_CONSENT_NOTICE,
    ConsentPurpose.AI_GENERATION: LegalDocType.AI_USAGE_POLICY,
}

REQUIRED_ACCOUNT_PURPOSES: tuple[ConsentPurpose, ...] = (
    ConsentPurpose.TERMS_OF_SERVICE,
    ConsentPurpose.PRIVACY_POLICY,
)


class LegalDocumentVersion(UUIDPrimaryKey, Base):
    __tablename__ = "legal_document_versions"
    __table_args__ = (UniqueConstraint("doc_type", "locale", "version"),)

    doc_type: Mapped[LegalDocType] = mapped_column(str_enum(LegalDocType, "legal_doc_type"))
    locale: Mapped[str] = mapped_column(String(16))
    version: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(String(500))
    content_hash: Mapped[str] = mapped_column(String(64))
    effective_at: Mapped[datetime]
    requires_reconsent: Mapped[bool] = mapped_column(default=True)
    is_draft: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow, server_default=func.now())


class ConsentRecord(UUIDPrimaryKey, Base):
    """Append-only (enforced by DB trigger). Latest row per purpose is the current state."""

    __tablename__ = "consent_records"
    __table_args__ = (Index("ix_consent_records_user_purpose", "user_id", "purpose", "created_at"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    purpose: Mapped[ConsentPurpose] = mapped_column(str_enum(ConsentPurpose, "consent_purpose"))
    granted: Mapped[bool]
    document_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("legal_document_versions.id", ondelete="RESTRICT")
    )
    ip_hash: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(256))
    created_at: Mapped[datetime] = mapped_column(default=utcnow, server_default=func.now())
