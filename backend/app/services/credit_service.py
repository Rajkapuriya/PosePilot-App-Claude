"""Credit ledger (ADR-005).

Every balance change is one append-only ledger row written in the same transaction as the
balance update, under a row lock on `credit_balances`. Idempotency keys make every operation
safe to repeat (worker retries, duplicate webhooks). Callers own the transaction (commit).

Semantics (available, reserved deltas):
  grant  (+n, 0)   reserve (-n, +n)   settle (0, -1)   release (+1, -1)
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.models.credits import CreditBalance, CreditLedgerEntry, LedgerEntryType
from app.models.user import User


@dataclass(frozen=True, slots=True)
class BalanceView:
    available: int
    reserved: int


class CreditService:
    def __init__(self, db: AsyncSession, settings: Settings) -> None:
        self.db = db
        self.s = settings

    async def _locked_balance(self, user_id: uuid.UUID) -> CreditBalance:
        await self.db.execute(
            insert(CreditBalance).values(user_id=user_id).on_conflict_do_nothing()
        )
        result = await self.db.execute(
            select(CreditBalance)
            .where(CreditBalance.user_id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return result.scalar_one()

    async def _apply(
        self,
        user_id: uuid.UUID,
        entry_type: LedgerEntryType,
        available_delta: int,
        reserved_delta: int,
        key: str,
        reason: str,
        *,
        job_id: uuid.UUID | None = None,
        pose_id: uuid.UUID | None = None,
    ) -> bool:
        """Apply once per idempotency key. Returns False if it was already applied."""
        balance = await self._locked_balance(user_id)
        available = balance.available + available_delta
        reserved = balance.reserved + reserved_delta
        if available < 0:
            raise AppError(
                ErrorCode.INSUFFICIENT_CREDITS,
                402,
                "Not enough credits",
                f"This needs {-available_delta} credits; you have {balance.available}.",
            )
        if reserved < 0:  # programming error: settling more than was reserved
            raise RuntimeError("credit reservation underflow")
        inserted = await self.db.execute(
            insert(CreditLedgerEntry)
            .values(
                user_id=user_id,
                entry_type=entry_type,
                available_delta=available_delta,
                reserved_delta=reserved_delta,
                available_after=available,
                reserved_after=reserved,
                idempotency_key=key,
                reason=reason,
                job_id=job_id,
                pose_id=pose_id,
            )
            .on_conflict_do_nothing(index_elements=["idempotency_key"])
            .returning(CreditLedgerEntry.id)
        )
        if inserted.scalar_one_or_none() is None:
            return False
        balance.available = available
        balance.reserved = reserved
        # Sessions run with autoflush off; flush so a later _apply in the same transaction
        # (which re-reads with populate_existing) sees this change.
        await self.db.flush()
        return True

    def _eligible_for_free_grant(self, user: User) -> bool:
        if user.is_guest or self.s.free_signup_credits <= 0:
            return False
        return user.email_verified_at is not None or not self.s.free_credits_require_verified_email

    async def ensure_account(self, user: User) -> None:
        """Create the balance row and apply the one-time free grant when eligible."""
        if self._eligible_for_free_grant(user):
            await self._apply(
                user.id,
                LedgerEntryType.GRANT,
                self.s.free_signup_credits,
                0,
                f"signup_grant:{user.id}",
                "signup_free_credits",
            )
        else:
            await self._locked_balance(user.id)

    async def balance(self, user: User) -> BalanceView:
        await self.ensure_account(user)
        await self.db.commit()
        row = await self.db.get(CreditBalance, user.id, populate_existing=True)
        assert row is not None  # noqa: S101 - created by ensure_account
        return BalanceView(available=row.available, reserved=row.reserved)

    async def reserve(self, user: User, amount: int, job_id: uuid.UUID) -> None:
        await self.ensure_account(user)
        await self._apply(
            user.id,
            LedgerEntryType.RESERVE,
            -amount,
            amount,
            f"reserve:{job_id}",
            "generation",
            job_id=job_id,
        )

    async def settle_pose(self, user_id: uuid.UUID, job_id: uuid.UUID, pose_id: uuid.UUID) -> bool:
        per = self.s.credits_per_preview
        return await self._apply(
            user_id,
            LedgerEntryType.SETTLE,
            0,
            -per,
            f"settle:{pose_id}",
            "preview_delivered",
            job_id=job_id,
            pose_id=pose_id,
        )

    async def release_pose(
        self, user_id: uuid.UUID, job_id: uuid.UUID, pose_id: uuid.UUID, reason: str
    ) -> bool:
        per = self.s.credits_per_preview
        return await self._apply(
            user_id,
            LedgerEntryType.RELEASE,
            per,
            -per,
            f"release:{pose_id}",
            reason[:64],
            job_id=job_id,
            pose_id=pose_id,
        )

    async def ledger_sum(self, user_id: uuid.UUID) -> int:
        """Reconciliation helper: must equal available + reserved."""
        result = await self.db.execute(
            select(
                func.coalesce(
                    func.sum(CreditLedgerEntry.available_delta + CreditLedgerEntry.reserved_delta),
                    0,
                )
            ).where(CreditLedgerEntry.user_id == user_id)
        )
        return int(result.scalar_one())


async def find_ledger_drift(db: AsyncSession) -> list[tuple[uuid.UUID, int, int]]:
    """Reconciliation: users whose balance (available + reserved) != sum of ledger deltas.

    Returns (user_id, balance_total, ledger_total) for every mismatch; empty means healthy.
    """
    ledger = (
        select(
            CreditLedgerEntry.user_id.label("user_id"),
            func.sum(CreditLedgerEntry.available_delta + CreditLedgerEntry.reserved_delta).label(
                "total"
            ),
        )
        .group_by(CreditLedgerEntry.user_id)
        .subquery()
    )
    rows = await db.execute(
        select(
            CreditBalance.user_id,
            CreditBalance.available + CreditBalance.reserved,
            func.coalesce(ledger.c.total, 0),
        )
        .outerjoin(ledger, ledger.c.user_id == CreditBalance.user_id)
        .where(CreditBalance.available + CreditBalance.reserved != func.coalesce(ledger.c.total, 0))
    )
    return [(uid, int(bal), int(led)) for uid, bal, led in rows.all()]
