import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import AuthContext, ContainerDep, DbDep, MemberDep, require_consent
from app.models.consent import ConsentPurpose
from app.schemas.common import Page
from app.schemas.studio import CaptureFeedbackIn, CaptureIn, CaptureOut
from app.services.capture_service import CaptureService

router = APIRouter(prefix="/captures", tags=["captures"])

ImageConsentDep = Annotated[AuthContext, Depends(require_consent(ConsentPurpose.IMAGE_PROCESSING))]


def _svc(db: DbDep, c: ContainerDep) -> CaptureService:
    return CaptureService(db, c.settings, c.storage)


SvcDep = Annotated[CaptureService, Depends(_svc)]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_capture(body: CaptureIn, auth: ImageConsentDep, svc: SvcDep) -> CaptureOut:
    return await svc.create(auth.user, body)


@router.get("")
async def list_captures(
    auth: MemberDep,
    svc: SvcDep,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> Page[CaptureOut]:
    return await svc.list_for(auth.user, cursor, limit)


@router.get("/{capture_id}")
async def get_capture(capture_id: uuid.UUID, auth: MemberDep, svc: SvcDep) -> CaptureOut:
    return await svc.get(auth.user, capture_id)


@router.post("/{capture_id}/feedback")
async def capture_feedback(
    capture_id: uuid.UUID, body: CaptureFeedbackIn, auth: MemberDep, svc: SvcDep
) -> CaptureOut:
    return await svc.feedback(auth.user, capture_id, body)


@router.delete("/{capture_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_capture(capture_id: uuid.UUID, auth: MemberDep, svc: SvcDep) -> None:
    await svc.delete(auth.user, capture_id)
