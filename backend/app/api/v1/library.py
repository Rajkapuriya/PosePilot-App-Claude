import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import DbDep, MemberDep
from app.models.pose import Difficulty, Orientation, PoseCategory, Posture
from app.schemas.studio import (
    STYLES,
    AccessibilityTag,
    PoseTemplateDetailOut,
    PoseTemplateOut,
    StyleOut,
)
from app.services.pose_library import PoseLibraryService, TemplateFilter

router = APIRouter(tags=["pose library"])


@router.get("/styles")
async def list_styles(auth: MemberDep) -> list[StyleOut]:
    return [StyleOut(slug=s, i18n_key=f"styles.{s}") for s in STYLES]


@router.get("/pose-templates")
async def list_templates(
    auth: MemberDep,
    db: DbDep,
    category: PoseCategory | None = None,
    posture: Posture | None = None,
    participants: Annotated[int | None, Query(ge=1, le=2)] = None,
    max_difficulty: Difficulty | None = None,
    orientation: Orientation | None = None,
    environment: Annotated[str | None, Query(max_length=32)] = None,
    style: Annotated[str | None, Query(max_length=32)] = None,
    accessibility: Annotated[list[AccessibilityTag] | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=40)] = None,
    favorites: bool = False,
) -> list[PoseTemplateOut]:
    f = TemplateFilter(
        category=category,
        posture=posture,
        participants=participants,
        max_difficulty=max_difficulty,
        orientation=orientation,
        environment=environment,
        style=style,
        accessibility=tuple(accessibility or ()),
        q=q,
        favorites_only=favorites,
    )
    return await PoseLibraryService(db).list_for(auth.user, f)


@router.get("/pose-templates/{template_id}")
async def get_template(template_id: uuid.UUID, auth: MemberDep, db: DbDep) -> PoseTemplateDetailOut:
    return await PoseLibraryService(db).get(auth.user, template_id)


@router.post("/pose-templates/{template_id}/favorite", status_code=status.HTTP_204_NO_CONTENT)
async def favorite_template(template_id: uuid.UUID, auth: MemberDep, db: DbDep) -> None:
    await PoseLibraryService(db).set_template_favorite(auth.user, template_id, True)


@router.delete("/pose-templates/{template_id}/favorite", status_code=status.HTTP_204_NO_CONTENT)
async def unfavorite_template(template_id: uuid.UUID, auth: MemberDep, db: DbDep) -> None:
    await PoseLibraryService(db).set_template_favorite(auth.user, template_id, False)
