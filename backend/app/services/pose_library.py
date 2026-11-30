"""Pose template library, favourites and the deterministic pose planner."""

import hashlib
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import not_found
from app.data.pose_templates import template_rows
from app.models.photoshoot import PhotoshootSession
from app.models.pose import (
    DIFFICULTY_RANK,
    Difficulty,
    FavoritePose,
    Orientation,
    PoseCategory,
    PoseTemplate,
    Posture,
)
from app.models.user import User
from app.schemas.ai import SceneAnalysisResult
from app.schemas.studio import PoseTemplateDetailOut, PoseTemplateOut

# Scene hazards that rule out templates carrying these safety tags.
HAZARD_EXCLUSIONS: dict[str, set[str]] = {
    "water_edge": {"jump", "dynamic"},
    "cliff_edge": {"jump", "dynamic", "railing"},
    "traffic": {"jump", "dynamic"},
    "uneven_ground": {"jump", "dynamic"},
    "slippery": {"jump", "dynamic"},
    "crowd": {"jump"},
}


@dataclass(frozen=True, slots=True)
class TemplateFilter:
    category: PoseCategory | None = None
    posture: Posture | None = None
    participants: int | None = None
    max_difficulty: Difficulty | None = None
    orientation: Orientation | None = None
    environment: str | None = None
    style: str | None = None
    accessibility: tuple[str, ...] = ()
    q: str | None = None
    favorites_only: bool = False


class PoseLibraryService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def _favorite_template_ids(self, user: User) -> set[uuid.UUID]:
        rows = await self.db.execute(
            select(FavoritePose.template_id).where(
                FavoritePose.user_id == user.id, FavoritePose.template_id.is_not(None)
            )
        )
        return {r for r in rows.scalars() if r is not None}

    async def list_for(self, user: User, f: TemplateFilter) -> list[PoseTemplateOut]:
        stmt = select(PoseTemplate).where(PoseTemplate.active.is_(True))
        if f.category:
            stmt = stmt.where(PoseTemplate.category == f.category)
        if f.posture:
            stmt = stmt.where(PoseTemplate.posture == f.posture)
        if f.participants:
            stmt = stmt.where(
                PoseTemplate.participants_min <= f.participants,
                PoseTemplate.participants_max >= f.participants,
            )
        if f.max_difficulty:
            allowed = [
                d for d, r in DIFFICULTY_RANK.items() if r <= DIFFICULTY_RANK[f.max_difficulty]
            ]
            stmt = stmt.where(PoseTemplate.difficulty.in_(allowed))
        if f.orientation and f.orientation is not Orientation.ANY:
            stmt = stmt.where(PoseTemplate.orientation.in_([f.orientation, Orientation.ANY]))
        if f.environment:
            stmt = stmt.where(PoseTemplate.environment_tags.contains([f.environment]))
        if f.style:
            stmt = stmt.where(PoseTemplate.style_tags.contains([f.style]))
        if f.accessibility:
            stmt = stmt.where(PoseTemplate.accessibility_tags.contains(list(f.accessibility)))
        if f.q:
            like = f"%{f.q.strip()[:40].replace('%', '').replace('_', '')}%"
            stmt = stmt.where(PoseTemplate.title.ilike(like) | PoseTemplate.description.ilike(like))
        favorites = await self._favorite_template_ids(user)
        if f.favorites_only:
            stmt = stmt.where(PoseTemplate.id.in_(favorites or {uuid.UUID(int=0)}))
        rows = await self.db.execute(stmt.order_by(PoseTemplate.sort_order).limit(100))
        return [
            PoseTemplateOut.model_validate(t).model_copy(update={"is_favorite": t.id in favorites})
            for t in rows.scalars()
        ]

    async def get(self, user: User, template_id: uuid.UUID) -> PoseTemplateDetailOut:
        template = await self.db.get(PoseTemplate, template_id)
        if template is None or not template.active:
            raise not_found("Pose")
        favorites = await self._favorite_template_ids(user)
        return PoseTemplateDetailOut.model_validate(template).model_copy(
            update={"is_favorite": template.id in favorites}
        )

    async def set_template_favorite(self, user: User, template_id: uuid.UUID, on: bool) -> None:
        template = await self.db.get(PoseTemplate, template_id)
        if template is None or not template.active:
            raise not_found("Pose")
        await set_favorite(self.db, user, template_id=template_id, on=on)


async def set_favorite(
    db: AsyncSession,
    user: User,
    *,
    on: bool,
    template_id: uuid.UUID | None = None,
    generated_pose_id: uuid.UUID | None = None,
) -> None:
    if on:
        index_where = (
            FavoritePose.template_id.is_not(None)
            if template_id
            else FavoritePose.generated_pose_id.is_not(None)
        )
        await db.execute(
            insert(FavoritePose)
            .values(user_id=user.id, template_id=template_id, generated_pose_id=generated_pose_id)
            .on_conflict_do_nothing(
                index_elements=["user_id", "template_id" if template_id else "generated_pose_id"],
                index_where=index_where,
            )
        )
    else:
        target = (
            FavoritePose.template_id == template_id
            if template_id
            else FavoritePose.generated_pose_id == generated_pose_id
        )
        existing = await db.execute(
            select(FavoritePose).where(FavoritePose.user_id == user.id, target)
        )
        for fav in existing.scalars():
            await db.delete(fav)
    await db.commit()


async def seed_pose_templates(db: AsyncSession) -> int:
    """Upsert the bundled original templates by slug. Returns number of rows written."""
    rows = template_rows()
    for row in rows:
        update = {k: v for k, v in row.items() if k != "slug"}
        await db.execute(
            insert(PoseTemplate)
            .values(**row)
            .on_conflict_do_update(index_elements=["slug"], set_=update)
        )
    await db.commit()
    return len(rows)


def plan_poses(
    templates: list[PoseTemplate],
    session: PhotoshootSession,
    scene: SceneAnalysisResult | None,
    count: int,
    seed: str,
) -> list[PoseTemplate]:
    """Deterministic, explainable selection: hard filters, safety exclusions, then scoring.

    An LLM re-ranker can be layered on later; the safety filter always runs last-word here.
    """
    excluded_tags: set[str] = set()
    for hazard in scene.hazards if scene else []:
        excluded_tags |= HAZARD_EXCLUSIONS.get(hazard, set())
    max_rank = DIFFICULTY_RANK[session.max_difficulty]
    candidates: list[tuple[float, PoseTemplate]] = []
    for t in templates:
        if not t.active:
            continue
        if not (t.participants_min <= session.participants <= t.participants_max):
            continue
        if DIFFICULTY_RANK[t.difficulty] > max_rank:
            continue
        if session.posture and t.posture is not session.posture:
            continue
        if session.category and t.category is not session.category:
            continue
        if not set(session.accessibility_tags) <= set(t.accessibility_tags):
            continue
        if excluded_tags & set(t.safety_tags):
            continue
        score = 0.0
        if scene and scene.environment in t.environment_tags:
            score += 3
        if session.style in t.style_tags:
            score += 2
        if t.orientation.value == session.orientation.value:
            score += 1
        # Stable per-job jitter for variety without randomness in tests.
        jitter = int(hashlib.sha256(f"{seed}:{t.slug}".encode()).hexdigest()[:6], 16) / 0xFFFFFF
        candidates.append((score + jitter, t))
    candidates.sort(key=lambda c: c[0], reverse=True)
    return [t for _, t in candidates[:count]]
