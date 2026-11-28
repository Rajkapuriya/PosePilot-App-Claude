import uuid
from datetime import datetime

from pydantic import Field

from app.models.consent import ConsentPurpose, LegalDocType
from app.schemas.common import ApiModel


class LegalDocumentOut(ApiModel):
    id: uuid.UUID
    doc_type: LegalDocType
    locale: str
    version: str
    title: str
    url: str
    effective_at: datetime
    is_draft: bool


class ConsentChange(ApiModel):
    purpose: ConsentPurpose
    granted: bool
    document_version_id: uuid.UUID | None = None


class ConsentUpdateIn(ApiModel):
    changes: list[ConsentChange] = Field(min_length=1, max_length=10)


class ConsentStateOut(ApiModel):
    purpose: ConsentPurpose
    granted: bool
    required: bool
    accepted_version_id: uuid.UUID | None
    current_document: LegalDocumentOut | None
    reconsent_required: bool
    updated_at: datetime | None


class ConsentSummaryOut(ApiModel):
    consents: list[ConsentStateOut]
    account_ready: bool
