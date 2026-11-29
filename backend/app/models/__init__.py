"""Import all models so Alembic autogenerate and metadata see every table."""

from app.models.audit import AuditLog
from app.models.base import Base
from app.models.capture import CapturedPhoto, CaptureMode
from app.models.consent import ConsentPurpose, ConsentRecord, LegalDocType, LegalDocumentVersion
from app.models.credits import AIProviderUsage, CreditBalance, CreditLedgerEntry, LedgerEntryType
from app.models.destination import AnalysisStatus, Destination, SceneAnalysis
from app.models.media import MediaAsset, MediaKind, MediaStatus
from app.models.photoshoot import (
    CreditState,
    GeneratedPose,
    GenerationJob,
    JobStage,
    JobStatus,
    PhotoshootSession,
    PoseInstruction,
    PoseStatus,
    photoshoot_reference_profiles,
)
from app.models.pose import FavoritePose, PoseTemplate
from app.models.reference import ReferenceImage, ReferenceProfile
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
    "AIProviderUsage",
    "AnalysisStatus",
    "AuditLog",
    "AuthIdentity",
    "AuthProvider",
    "Base",
    "CaptureMode",
    "CapturedPhoto",
    "ConsentPurpose",
    "ConsentRecord",
    "CreditBalance",
    "CreditLedgerEntry",
    "CreditState",
    "Destination",
    "FavoritePose",
    "GeneratedPose",
    "GenerationJob",
    "JobStage",
    "JobStatus",
    "LedgerEntryType",
    "LegalDocType",
    "LegalDocumentVersion",
    "MediaAsset",
    "MediaKind",
    "MediaStatus",
    "OneTimeToken",
    "OneTimeTokenPurpose",
    "PhotoshootSession",
    "PoseInstruction",
    "PoseStatus",
    "PoseTemplate",
    "ReferenceImage",
    "ReferenceProfile",
    "RefreshToken",
    "SceneAnalysis",
    "User",
    "UserProfile",
    "UserRole",
    "UserSession",
    "UserStatus",
    "photoshoot_reference_profiles",
]
