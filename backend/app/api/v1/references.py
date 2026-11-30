import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import AuthContext, ContainerDep, DbDep, MemberDep, require_consent
from app.models.consent import ConsentPurpose
from app.schemas.studio import (
    ReferenceImageIn,
    ReferenceProfileIn,
    ReferenceProfileOut,
    ReferenceProfilePatch,
)
from app.services.reference_service import ReferenceService

router = APIRouter(prefix="/reference-profiles", tags=["references"])

ImageConsentDep = Annotated[AuthContext, Depends(require_consent(ConsentPurpose.IMAGE_PROCESSING))]


def _svc(db: DbDep, c: ContainerDep) -> ReferenceService:
    return ReferenceService(db, c.settings, c.storage)


SvcDep = Annotated[ReferenceService, Depends(_svc)]


@router.get("")
async def list_profiles(auth: MemberDep, svc: SvcDep) -> list[ReferenceProfileOut]:
    return await svc.list_for(auth.user)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_profile(
    body: ReferenceProfileIn, auth: ImageConsentDep, svc: SvcDep
) -> ReferenceProfileOut:
    return await svc.create(auth.user, body)


@router.get("/{profile_id}")
async def get_profile(profile_id: uuid.UUID, auth: MemberDep, svc: SvcDep) -> ReferenceProfileOut:
    return await svc.get(auth.user, profile_id)


@router.patch("/{profile_id}")
async def rename_profile(
    profile_id: uuid.UUID, body: ReferenceProfilePatch, auth: MemberDep, svc: SvcDep
) -> ReferenceProfileOut:
    return await svc.rename(auth.user, profile_id, body)


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_profile(profile_id: uuid.UUID, auth: MemberDep, svc: SvcDep) -> None:
    await svc.delete(auth.user, profile_id)


@router.post("/{profile_id}/images", status_code=status.HTTP_201_CREATED)
async def add_image(
    profile_id: uuid.UUID, body: ReferenceImageIn, auth: ImageConsentDep, svc: SvcDep
) -> ReferenceProfileOut:
    return await svc.add_image(auth.user, profile_id, body)


@router.delete("/{profile_id}/images/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_image(
    profile_id: uuid.UUID, image_id: uuid.UUID, auth: MemberDep, svc: SvcDep
) -> None:
    await svc.remove_image(auth.user, profile_id, image_id)
