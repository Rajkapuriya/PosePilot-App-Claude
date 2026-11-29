from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import ContainerDep, DbDep, MemberDep
from app.models.credits import CreditLedgerEntry
from app.schemas.common import Page
from app.schemas.studio import CreditBalanceOut, LedgerEntryOut
from app.services.common import page
from app.services.credit_service import CreditService

router = APIRouter(prefix="/billing", tags=["billing"])


@router.get("/credits")
async def credits(auth: MemberDep, db: DbDep, c: ContainerDep) -> CreditBalanceOut:
    view = await CreditService(db, c.settings).balance(auth.user)
    return CreditBalanceOut(
        available=view.available,
        reserved=view.reserved,
        credits_per_preview=c.settings.credits_per_preview,
    )


@router.get("/transactions")
async def transactions(
    auth: MemberDep,
    db: DbDep,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> Page[LedgerEntryOut]:
    stmt = select(CreditLedgerEntry).where(CreditLedgerEntry.user_id == auth.user.id)
    rows, next_cursor = await page(db, stmt, CreditLedgerEntry.id, cursor, limit)
    return Page[LedgerEntryOut](
        items=[LedgerEntryOut.model_validate(r) for r in rows], next_cursor=next_cursor
    )
