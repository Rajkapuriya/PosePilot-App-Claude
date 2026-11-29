import enum
import uuid
from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.ids import utcnow
from app.models.base import Base, UUIDPrimaryKey, str_enum


class CreditBalance(Base):
    """Materialised balance; only ever changed together with a ledger row (CreditService)."""

    __tablename__ = "credit_balances"
    __table_args__ = (
        CheckConstraint("available >= 0", name="available_non_negative"),
        CheckConstraint("reserved >= 0", name="reserved_non_negative"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    available: Mapped[int] = mapped_column(default=0)
    reserved: Mapped[int] = mapped_column(default=0)
    updated_at: Mapped[datetime] = mapped_column(
        default=utcnow, server_default=func.now(), onupdate=utcnow
    )


class LedgerEntryType(enum.StrEnum):
    GRANT = "grant"
    RESERVE = "reserve"
    SETTLE = "settle"
    RELEASE = "release"
    REFUND = "refund"
    EXPIRE = "expire"
    ADMIN_ADJUST = "admin_adjust"


class CreditLedgerEntry(UUIDPrimaryKey, Base):
    """Append-only (DB trigger). Sum of deltas == available + reserved for every user.

    job_id / pose_id are deliberately *not* foreign keys: financial history must survive
    deletion of the content it refers to.
    """

    __tablename__ = "credit_ledger"
    __table_args__ = (Index("ix_credit_ledger_user", "user_id", "id"),)

    # NO ACTION on delete: the account purge job (Phase 5) pseudonymises financial rows.
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    entry_type: Mapped[LedgerEntryType] = mapped_column(
        str_enum(LedgerEntryType, "ledger_entry_type")
    )
    available_delta: Mapped[int]
    reserved_delta: Mapped[int]
    available_after: Mapped[int]
    reserved_after: Mapped[int]
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)
    reason: Mapped[str] = mapped_column(String(64))
    job_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    pose_id: Mapped[uuid.UUID | None]
    created_at: Mapped[datetime] = mapped_column(default=utcnow, server_default=func.now())


class AIProviderUsage(UUIDPrimaryKey, Base):
    """One row per provider call: cost and latency accounting (no prompts or images)."""

    __tablename__ = "ai_provider_usage"
    __table_args__ = (Index("ix_ai_provider_usage_created", "created_at"),)

    job_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    pose_id: Mapped[uuid.UUID | None]
    destination_id: Mapped[uuid.UUID | None]
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(64))
    operation: Mapped[str] = mapped_column(String(32))
    outcome: Mapped[str] = mapped_column(String(32))
    latency_ms: Mapped[int]
    cost_micros_usd: Mapped[int] = mapped_column(BigInteger, default=0)
    created_at: Mapped[datetime] = mapped_column(default=utcnow, server_default=func.now())
