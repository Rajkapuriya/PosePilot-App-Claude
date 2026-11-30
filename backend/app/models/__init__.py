"""Import all models so Alembic autogenerate and metadata see every table."""

from app.models.audit import AuditLog
from app.models.base import Base
from app.models.consent import ConsentPurpose, ConsentRecord, LegalDocType, LegalDocumentVersion
from app.models.media import MediaAsset, MediaKind, MediaStatus
from app.models.user import (
    AuthIdentity,
    AuthProvider,
    OneTimeToken,
    OneTimeTokenPurpose,
    RefreshToken,
    User,
    UserProfile,
    UserRole,
    UserSession,
    UserStatus,
)

__all__ = [
    "AuditLog",
    "AuthIdentity",
    "AuthProvider",
    "Base",
    "ConsentPurpose",
    "ConsentRecord",
    "LegalDocType",
    "LegalDocumentVersion",
    "MediaAsset",
    "MediaKind",
    "MediaStatus",
    "OneTimeToken",
    "OneTimeTokenPurpose",
    "RefreshToken",
    "User",
    "UserProfile",
    "UserRole",
    "UserSession",
    "UserStatus",
]
