"""Purpose-level consent with versioned legal documents.

A doc-backed consent counts as valid only while the accepted version is current, or the
newer version does not require re-consent.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ErrorCode
from app.core.ids import utcnow
from app.models.consent import (
    PURPOSE_DOCUMENT,
    REQUIRED_ACCOUNT_PURPOSES,
    ConsentPurpose,
    ConsentRecord,
    LegalDocType,
    LegalDocumentVersion,
)
from app.models.user import User
from app.schemas.consent import (
    ConsentChange,
    ConsentStateOut,
    ConsentSummaryOut,
    LegalDocumentOut,
)
from app.services.audit import RequestMeta, record_audit

DEFAULT_LOCALE = "en"


@dataclass(frozen=True, slots=True)
class _State:
    granted: bool
    accepted_version_id: uuid.UUID | None
    current_doc: LegalDocumentVersion | None
    reconsent_required: bool
    updated_at: datetime | None

    @property
    def valid(self) -> bool:
        return self.granted and not self.reconsent_required


class ConsentService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def current_document(
        self, doc_type: LegalDocType, locale: str
    ) -> LegalDocumentVersion | None:
        for loc in dict.fromkeys((locale, DEFAULT_LOCALE)):
            result = await self.db.execute(
                select(LegalDocumentVersion)
                .where(
                    LegalDocumentVersion.doc_type == doc_type,
                    LegalDocumentVersion.locale == loc,
                    LegalDocumentVersion.effective_at <= utcnow(),
                )
                .order_by(LegalDocumentVersion.effective_at.desc())
                .limit(1)
            )
            doc = result.scalar_one_or_none()
            if doc:
                return doc
        return None

    async def current_documents(self, locale: str) -> list[LegalDocumentVersion]:
        docs = [await self.current_document(t, locale) for t in LegalDocType]
        return [d for d in docs if d is not None]

    async def _latest_records(self, user_id: uuid.UUID) -> dict[ConsentPurpose, ConsentRecord]:
        result = await self.db.execute(
            select(ConsentRecord)
            .where(ConsentRecord.user_id == user_id)
            .order_by(ConsentRecord.purpose, ConsentRecord.created_at.desc())
            .ext(distinct_on(ConsentRecord.purpose))
        )
        return {r.purpose: r for r in result.scalars()}

    async def _states(self, user: User) -> dict[ConsentPurpose, _State]:
        latest = await self._latest_records(user.id)
        states: dict[ConsentPurpose, _State] = {}
        for purpose in ConsentPurpose:
            rec = latest.get(purpose)
            doc_type = PURPOSE_DOCUMENT.get(purpose)
            current = await self.current_document(doc_type, user.locale) if doc_type else None
            granted = bool(rec and rec.granted)
            reconsent = False
            if (
                granted
                and current is not None
                and rec is not None
                and rec.document_version_id != current.id
                and current.requires_reconsent
            ):
                accepted = (
                    await self.db.get(LegalDocumentVersion, rec.document_version_id)
                    if rec.document_version_id
                    else None
                )
                # Same doc in another locale with the same version is equivalent.
                reconsent = accepted is None or accepted.version != current.version
            states[purpose] = _State(
                granted=granted,
                accepted_version_id=rec.document_version_id if rec else None,
                current_doc=current,
                reconsent_required=reconsent,
                updated_at=rec.created_at if rec else None,
            )
        return states

    async def summary(self, user: User) -> ConsentSummaryOut:
        states = await self._states(user)
        items = [
            ConsentStateOut(
                purpose=p,
                granted=s.granted,
                required=p in REQUIRED_ACCOUNT_PURPOSES,
                accepted_version_id=s.accepted_version_id,
                current_document=LegalDocumentOut.model_validate(s.current_doc)
                if s.current_doc
                else None,
                reconsent_required=s.reconsent_required,
                updated_at=s.updated_at,
            )
            for p, s in states.items()
        ]
        ready = all(states[p].valid for p in REQUIRED_ACCOUNT_PURPOSES)
        return ConsentSummaryOut(consents=items, account_ready=ready)

    async def has_valid(self, user: User, purposes: tuple[ConsentPurpose, ...]) -> bool:
        states = await self._states(user)
        return all(states[p].valid for p in purposes)

    async def apply(
        self, user: User, changes: list[ConsentChange], meta: RequestMeta
    ) -> ConsentSummaryOut:
        seen: set[ConsentPurpose] = set()
        for change in changes:
            if change.purpose in seen:
                raise AppError(ErrorCode.VALIDATION_ERROR, 422, "Duplicate consent purpose")
            seen.add(change.purpose)
            doc_type = PURPOSE_DOCUMENT.get(change.purpose)
            doc_id: uuid.UUID | None = None
            if change.granted and doc_type is not None:
                current = await self.current_document(doc_type, user.locale)
                if current is None:
                    raise AppError(
                        ErrorCode.CONSENT_DOCUMENT_OUTDATED,
                        409,
                        "No published document for this consent purpose",
                    )
                if change.document_version_id != current.id:
                    raise AppError(
                        ErrorCode.CONSENT_DOCUMENT_OUTDATED,
                        409,
                        "Please review the latest version of this document",
                        detail=f"current_document_id={current.id}",
                    )
                doc_id = current.id
            self.db.add(
                ConsentRecord(
                    user_id=user.id,
                    purpose=change.purpose,
                    granted=change.granted,
                    document_version_id=doc_id,
                    ip_hash=meta.ip_hash,
                    user_agent=(meta.user_agent or "")[:256] or None,
                )
            )
            record_audit(
                self.db,
                "consent.granted" if change.granted else "consent.withdrawn",
                actor_id=user.id,
                target_type="consent",
                target_id=change.purpose.value,
                meta=meta,
            )
        await self.db.commit()
        return await self.summary(user)
