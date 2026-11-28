import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import AuthContext, ContainerDep, DbDep, MemberDep, require_consent
from app.models.consent import ConsentPurpose
from app.schemas.media import ConfirmUploadIn, MediaOut, UploadUrlIn, UploadUrlOut
from app.services.media_service import MediaService

router = APIRouter(prefix="/media", tags=["media"])

ImageConsentDep = Annotated[AuthContext, Depends(require_consent(ConsentPurpose.IMAGE_PROCESSING))]


@router.post("/upload-url", status_code=status.HTTP_201_CREATED)
async def create_upload_url(
    body: UploadUrlIn, auth: ImageConsentDep, db: DbDep, c: ContainerDep
) -> UploadUrlOut:
    return await MediaService(db, c.settings, c.storage, c.tasks, c.rate_limiter).create_upload(
        auth.user, body
    )


@router.post("/confirm-upload", status_code=status.HTTP_202_ACCEPTED)
async def confirm_upload(
    body: ConfirmUploadIn, auth: ImageConsentDep, db: DbDep, c: ContainerDep
) -> MediaOut:
    return await MediaService(db, c.settings, c.storage, c.tasks).confirm_upload(
        auth.user, body.media_id
    )


@router.get("/{media_id}")
async def get_media(media_id: uuid.UUID, auth: MemberDep, db: DbDep, c: ContainerDep) -> MediaOut:
    return await MediaService(db, c.settings, c.storage).get(auth.user, media_id)


@router.delete("/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_media(media_id: uuid.UUID, auth: MemberDep, db: DbDep, c: ContainerDep) -> None:
    # Deletion is allowed even if consent was withdrawn — users must always be able to erase.
    await MediaService(db, c.settings, c.storage).delete(auth.user, media_id)
