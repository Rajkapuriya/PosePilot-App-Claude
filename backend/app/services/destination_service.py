"""Destinations (scene photos) and asynchronous scene analysis."""

import time
import uuid

import structlog
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode, not_found
from app.models.consent import ConsentPurpose
from app.models.credits import AIProviderUsage
from app.models.destination import AnalysisStatus, Destination, SceneAnalysis
from app.models.media import MediaAsset, MediaKind, MediaStatus
from app.models.user import User
from app.providers.ai.ports import AIProviders, ImageInput, ProviderError
from app.providers.storage import ObjectStorage
from app.providers.tasks import TaskQueue
from app.schemas.ai import SCENE_SCHEMA_VERSION, SceneAnalysisResult
from app.schemas.common import Page
from app.schemas.studio import DestinationIn, DestinationOut, DestinationPatch
from app.security.rate_limit import RateLimiter
from app.services.common import ImageSigner, delete_media_assets, media_by_id, owned_media, page
from app.services.consent_service import ConsentService

log = structlog.get_logger(__name__)

ANALYZE_TASK = "ai.analyze_scene"


class DestinationService:
    def __init__(
        self,
        db: AsyncSession,
        settings: Settings,
        storage: ObjectStorage,
        tasks: TaskQueue | None = None,
        rate_limiter: RateLimiter | None = None,
    ) -> None:
        self.db = db
        self.s = settings
        self.storage = storage
        self.tasks = tasks
        self.rl = rate_limiter
        self.signer = ImageSigner(settings, storage)

    async def owned(self, user: User, destination_id: uuid.UUID) -> Destination:
        result = await self.db.execute(
            select(Destination).where(
                Destination.id == destination_id, Destination.owner_id == user.id
            )
        )
        dest = result.scalar_one_or_none()
        if dest is None:
            raise not_found("Destination")
        return dest

    async def analysis_for(self, destination_id: uuid.UUID) -> SceneAnalysis | None:
        result = await self.db.execute(
            select(SceneAnalysis).where(SceneAnalysis.destination_id == destination_id)
        )
        return result.scalar_one_or_none()

    async def _out(self, dest: Destination, media: MediaAsset | None) -> DestinationOut:
        image = self.signer.view(media)
        if image is None:
            raise not_found("Destination")
        analysis = await self.analysis_for(dest.id)
        return DestinationOut(
            id=dest.id,
            name=dest.name,
            image=image,
            analysis_status=dest.analysis_status,
            analysis_error=dest.analysis_error,
            analysis=SceneAnalysisResult.model_validate(analysis.result) if analysis else None,
            analysis_provider=analysis.provider if analysis else None,
            created_at=dest.created_at,
        )

    async def create(self, user: User, data: DestinationIn) -> DestinationOut:
        media = await owned_media(self.db, user, data.media_id, MediaKind.DESTINATION)
        existing = await self.db.scalar(
            select(Destination.id).where(Destination.media_id == media.id)
        )
        if existing is not None:
            raise AppError(ErrorCode.CONFLICT, 409, "This photo is already a destination")
        dest = Destination(owner_id=user.id, media_id=media.id, name=data.name)
        self.db.add(dest)
        await self.db.commit()
        return await self._out(dest, media)

    async def list_for(self, user: User, cursor: str | None, limit: int) -> Page[DestinationOut]:
        stmt = (
            select(Destination)
            .join(MediaAsset, MediaAsset.id == Destination.media_id)
            .where(Destination.owner_id == user.id, MediaAsset.status != MediaStatus.DELETED)
        )
        rows, next_cursor = await page(self.db, stmt, Destination.id, cursor, limit)
        media = await media_by_id(self.db, [d.media_id for d in rows])
        items = [await self._out(d, media.get(d.media_id)) for d in rows]
        return Page[DestinationOut](items=items, next_cursor=next_cursor)

    async def get(self, user: User, destination_id: uuid.UUID) -> DestinationOut:
        dest = await self.owned(user, destination_id)
        return await self._out(dest, await self.db.get(MediaAsset, dest.media_id))

    async def rename(
        self, user: User, destination_id: uuid.UUID, data: DestinationPatch
    ) -> DestinationOut:
        dest = await self.owned(user, destination_id)
        dest.name = data.name
        await self.db.commit()
        return await self.get(user, destination_id)

    async def delete(self, user: User, destination_id: uuid.UUID) -> None:
        dest = await self.owned(user, destination_id)
        media = await self.db.get(MediaAsset, dest.media_id)
        if media:
            await delete_media_assets(self.db, self.storage, [media])
        await self.db.delete(dest)
        await self.db.commit()

    async def request_analysis(self, user: User, destination_id: uuid.UUID) -> DestinationOut:
        dest = await self.owned(user, destination_id)
        media = await self.db.get(MediaAsset, dest.media_id)
        if media is None or media.status is not MediaStatus.READY:
            raise AppError(
                ErrorCode.MEDIA_NOT_READY, 409, "The photo is still being checked; try again"
            )
        if dest.analysis_status in (AnalysisStatus.PENDING, AnalysisStatus.READY):
            return await self._out(dest, media)  # idempotent
        if self.rl:
            await self.rl.hit(
                "scene",
                str(user.id),
                limit=self.s.rl_scene_analysis_per_user_per_hour,
                window_seconds=3600,
            )
        dest.analysis_status = AnalysisStatus.PENDING
        dest.analysis_error = None
        await self.db.commit()
        if self.tasks:
            self.tasks.enqueue(ANALYZE_TASK, destination_id=str(dest.id), locale=user.locale)
        return await self._out(dest, media)


async def run_scene_analysis(
    db: AsyncSession,
    storage: ObjectStorage,
    ai: AIProviders,
    destination_id: uuid.UUID,
    locale: str = "en",
) -> AnalysisStatus:
    """Worker step. Idempotent: only PENDING destinations are analysed."""
    dest = await db.get(Destination, destination_id, with_for_update=True)
    if dest is None or dest.analysis_status is not AnalysisStatus.PENDING:
        return dest.analysis_status if dest else AnalysisStatus.NONE
    media = await db.get(MediaAsset, dest.media_id)
    if media is None or media.status is not MediaStatus.READY:
        dest.analysis_status = AnalysisStatus.FAILED
        dest.analysis_error = "media_unavailable"
        await db.commit()
        return dest.analysis_status

    # Re-check consent at execution time: it may have been withdrawn after queueing.
    owner = await db.get(User, dest.owner_id)
    consents = ConsentService(db)
    if owner is None or not await consents.has_valid(owner, (ConsentPurpose.IMAGE_PROCESSING,)):
        dest.analysis_status = AnalysisStatus.FAILED
        dest.analysis_error = "consent_withdrawn"
        await db.commit()
        return dest.analysis_status
    analyzer, provider = ai.scene, ai.name
    if ai.scene_trains_on_inputs and not await consents.has_valid(
        owner, (ConsentPurpose.RESEARCH,)
    ):
        # No training on user photos by default: use the local, non-AI analyser instead.
        if ai.scene_fallback is None:
            dest.analysis_status = AnalysisStatus.FAILED
            dest.analysis_error = "research_consent_required"
            await db.commit()
            return dest.analysis_status
        analyzer, provider = ai.scene_fallback, "mock"

    data = await storage.get_bytes(media.storage_key)
    started = time.perf_counter()
    outcome = "ok"
    model = "unknown"
    try:
        output = await analyzer.analyze(
            ImageInput(data=data, content_type=media.content_type or "image/jpeg", role="scene"),
            locale,
        )
        provider, model = output.meta.provider, output.meta.model
        # Re-validate even though adapters return the model: defence in depth.
        result = SceneAnalysisResult.model_validate(output.result.model_dump())
    except (ProviderError, ValidationError) as exc:
        outcome = getattr(exc, "code", "invalid_output")
        db.add(
            AIProviderUsage(
                destination_id=dest.id,
                provider=provider,
                model=model,
                operation="scene_analysis",
                outcome=outcome,
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
        )
        dest.analysis_status = AnalysisStatus.FAILED
        dest.analysis_error = outcome[:48]
        await db.commit()
        log.warning("scene_analysis_failed", destination_id=str(dest.id), code=outcome)
        return dest.analysis_status

    db.add(
        AIProviderUsage(
            destination_id=dest.id,
            provider=provider,
            model=model,
            operation="scene_analysis",
            outcome=outcome,
            latency_ms=int((time.perf_counter() - started) * 1000),
            cost_micros_usd=output.meta.cost_micros_usd,
        )
    )
    existing = (
        await db.execute(select(SceneAnalysis).where(SceneAnalysis.destination_id == dest.id))
    ).scalar_one_or_none()
    payload = result.model_dump(mode="json")
    if existing:
        existing.result, existing.provider, existing.model = payload, provider, model
    else:
        db.add(
            SceneAnalysis(
                destination_id=dest.id,
                provider=provider,
                model=model,
                schema_version=SCENE_SCHEMA_VERSION,
                result=payload,
            )
        )
    dest.analysis_status = AnalysisStatus.READY
    await db.commit()
    return dest.analysis_status
