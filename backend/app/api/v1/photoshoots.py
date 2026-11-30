import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, status

from app.api.deps import AuthContext, ContainerDep, DbDep, MemberDep, require_consent
from app.models.consent import ConsentPurpose
from app.schemas.common import Page
from app.schemas.studio import (
    GeneratedPoseOut,
    GenerationJobOut,
    PhotoshootIn,
    PhotoshootOut,
    PoseDetailOut,
)
from app.services.photoshoot_service import PhotoshootService

router = APIRouter(tags=["photoshoots"])

GenerationConsentDep = Annotated[
    AuthContext,
    Depends(require_consent(ConsentPurpose.IMAGE_PROCESSING, ConsentPurpose.AI_GENERATION)),
]
IdempotencyKey = Annotated[str | None, Header(alias="Idempotency-Key")]


def _svc(db: DbDep, c: ContainerDep) -> PhotoshootService:
    return PhotoshootService(
        db,
        c.settings,
        c.storage,
        provider_name=c.ai.image_provider,
        tasks=c.tasks,
        rate_limiter=c.rate_limiter,
    )


SvcDep = Annotated[PhotoshootService, Depends(_svc)]
Limit = Annotated[int, Query(ge=1, le=50)]


@router.post("/photoshoots", status_code=status.HTTP_201_CREATED)
async def create_photoshoot(
    body: PhotoshootIn, auth: GenerationConsentDep, svc: SvcDep
) -> PhotoshootOut:
    return await svc.create(auth.user, body)


@router.get("/photoshoots")
async def list_photoshoots(
    auth: MemberDep, svc: SvcDep, cursor: str | None = None, limit: Limit = 20
) -> Page[PhotoshootOut]:
    return await svc.list_for(auth.user, cursor, limit)


@router.get("/photoshoots/{session_id}")
async def get_photoshoot(session_id: uuid.UUID, auth: MemberDep, svc: SvcDep) -> PhotoshootOut:
    return await svc.get(auth.user, session_id)


@router.delete("/photoshoots/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_photoshoot(session_id: uuid.UUID, auth: MemberDep, svc: SvcDep) -> None:
    await svc.delete(auth.user, session_id)


@router.post("/photoshoots/{session_id}/generate", status_code=status.HTTP_202_ACCEPTED)
async def generate(
    session_id: uuid.UUID,
    auth: GenerationConsentDep,
    svc: SvcDep,
    idempotency_key: IdempotencyKey = None,
) -> GenerationJobOut:
    """Reserves credits and queues preview generation. Repeat-safe via Idempotency-Key."""
    return await svc.generate(auth.user, session_id, idempotency_key)


@router.get("/generation-jobs/{job_id}")
async def get_job(job_id: uuid.UUID, auth: MemberDep, svc: SvcDep) -> GenerationJobOut:
    return await svc.get_job(auth.user, job_id)


@router.post("/generation-jobs/{job_id}/cancel")
async def cancel_job(job_id: uuid.UUID, auth: MemberDep, svc: SvcDep) -> GenerationJobOut:
    return await svc.cancel(auth.user, job_id)


@router.get("/poses")
async def gallery(
    auth: MemberDep,
    svc: SvcDep,
    cursor: str | None = None,
    limit: Limit = 20,
    favorites: bool = False,
) -> Page[GeneratedPoseOut]:
    return await svc.gallery(auth.user, cursor, limit, favorites)


@router.get("/poses/{pose_id}")
async def get_pose(pose_id: uuid.UUID, auth: MemberDep, svc: SvcDep) -> PoseDetailOut:
    return await svc.pose_detail(auth.user, pose_id)


@router.post("/poses/{pose_id}/regenerate", status_code=status.HTTP_202_ACCEPTED)
async def regenerate_pose(
    pose_id: uuid.UUID,
    auth: GenerationConsentDep,
    svc: SvcDep,
    idempotency_key: IdempotencyKey = None,
) -> GenerationJobOut:
    return await svc.regenerate(auth.user, pose_id, idempotency_key)


@router.post("/poses/{pose_id}/favorite", status_code=status.HTTP_204_NO_CONTENT)
async def favorite_pose(pose_id: uuid.UUID, auth: MemberDep, svc: SvcDep) -> None:
    await svc.set_pose_favorite(auth.user, pose_id, True)


@router.delete("/poses/{pose_id}/favorite", status_code=status.HTTP_204_NO_CONTENT)
async def unfavorite_pose(pose_id: uuid.UUID, auth: MemberDep, svc: SvcDep) -> None:
    await svc.set_pose_favorite(auth.user, pose_id, False)
