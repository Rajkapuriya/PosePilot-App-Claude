import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import AuthContext, ContainerDep, DbDep, MemberDep, require_consent
from app.models.consent import ConsentPurpose
from app.schemas.common import Page
from app.schemas.studio import DestinationIn, DestinationOut, DestinationPatch
from app.services.destination_service import DestinationService

router = APIRouter(prefix="/destinations", tags=["destinations"])

ImageConsentDep = Annotated[AuthContext, Depends(require_consent(ConsentPurpose.IMAGE_PROCESSING))]


def _svc(db: DbDep, c: ContainerDep) -> DestinationService:
    return DestinationService(db, c.settings, c.storage, c.tasks, c.rate_limiter)


SvcDep = Annotated[DestinationService, Depends(_svc)]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_destination(
    body: DestinationIn, auth: ImageConsentDep, svc: SvcDep
) -> DestinationOut:
    return await svc.create(auth.user, body)


@router.get("")
async def list_destinations(
    auth: MemberDep,
    svc: SvcDep,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> Page[DestinationOut]:
    return await svc.list_for(auth.user, cursor, limit)


@router.get("/{destination_id}")
async def get_destination(
    destination_id: uuid.UUID, auth: MemberDep, svc: SvcDep
) -> DestinationOut:
    return await svc.get(auth.user, destination_id)


@router.patch("/{destination_id}")
async def rename_destination(
    destination_id: uuid.UUID, body: DestinationPatch, auth: MemberDep, svc: SvcDep
) -> DestinationOut:
    return await svc.rename(auth.user, destination_id, body)


@router.delete("/{destination_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_destination(destination_id: uuid.UUID, auth: MemberDep, svc: SvcDep) -> None:
    await svc.delete(auth.user, destination_id)


@router.post("/{destination_id}/analyze", status_code=status.HTTP_202_ACCEPTED)
async def analyze_destination(
    destination_id: uuid.UUID, auth: ImageConsentDep, svc: SvcDep
) -> DestinationOut:
    return await svc.request_analysis(auth.user, destination_id)
