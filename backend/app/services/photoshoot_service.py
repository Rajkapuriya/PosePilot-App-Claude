"""Photoshoot sessions, generation jobs (API side), gallery and saved poses."""

import re
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode, not_found
from app.core.ids import utcnow, uuid7
from app.models.credits import AIProviderUsage
from app.models.destination import AnalysisStatus, Destination, SceneAnalysis
from app.models.media import MediaAsset, MediaStatus
from app.models.photoshoot import (
    TERMINAL_JOB_STATUSES,
    CreditState,
    GeneratedPose,
    GenerationJob,
    JobStage,
    JobStatus,
    PhotoshootSession,
    PoseInstruction,
    PoseStatus,
    photoshoot_reference_profiles,
)
from app.models.pose import FavoritePose, Orientation, PoseTemplate
from app.models.reference import ReferenceProfile
from app.models.user import User
from app.providers.storage import ObjectStorage
from app.providers.tasks import TaskQueue
from app.schemas.ai import PoseInstructionsContent, SceneAnalysisResult
from app.schemas.common import Page
from app.schemas.studio import (
    CreditsSummary,
    GeneratedPoseOut,
    GenerationJobOut,
    GenerationJobSummary,
    PhotoshootIn,
    PhotoshootOut,
    PoseDetailOut,
    PoseTemplateOut,
)
from app.security.rate_limit import RateLimiter
from app.services.common import ImageSigner, delete_media_assets, media_by_id, page
from app.services.credit_service import CreditService
from app.services.pose_library import plan_poses, set_favorite
from app.services.reference_service import ReferenceService

GENERATE_TASK = "ai.generate_job"
IDEMPOTENCY_KEY = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def validate_idempotency_key(key: str | None) -> str:
    if not key:
        raise AppError(
            ErrorCode.IDEMPOTENCY_KEY_REQUIRED, 400, "Idempotency-Key header is required"
        )
    if not IDEMPOTENCY_KEY.match(key):
        raise AppError(
            ErrorCode.VALIDATION_ERROR, 422, "Idempotency-Key must be 8-64 URL-safe characters"
        )
    return key


class PhotoshootService:
    def __init__(
        self,
        db: AsyncSession,
        settings: Settings,
        storage: ObjectStorage,
        *,
        provider_name: str = "mock",
        tasks: TaskQueue | None = None,
        rate_limiter: RateLimiter | None = None,
    ) -> None:
        self.db = db
        self.s = settings
        self.storage = storage
        self.provider_name = provider_name
        self.tasks = tasks
        self.rl = rate_limiter
        self.signer = ImageSigner(settings, storage)
        self.credits = CreditService(db, settings)

    # ------------------------------------------------------------ sessions
    async def _owned_session(self, user: User, session_id: uuid.UUID) -> PhotoshootSession:
        result = await self.db.execute(
            select(PhotoshootSession).where(
                PhotoshootSession.id == session_id, PhotoshootSession.owner_id == user.id
            )
        )
        session = result.scalar_one_or_none()
        if session is None:
            raise not_found("Photoshoot")
        return session

    async def _profile_ids(self, session_id: uuid.UUID) -> list[uuid.UUID]:
        rows = await self.db.execute(
            select(photoshoot_reference_profiles.c.profile_id).where(
                photoshoot_reference_profiles.c.session_id == session_id
            )
        )
        return list(rows.scalars())

    async def _session_out(self, session: PhotoshootSession) -> PhotoshootOut:
        latest = (
            await self.db.execute(
                select(GenerationJob)
                .where(GenerationJob.session_id == session.id)
                .order_by(GenerationJob.id.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        cover = None
        if latest is not None:
            first_media = await self.db.scalar(
                select(GeneratedPose.media_id)
                .where(
                    GeneratedPose.job_id == latest.id,
                    GeneratedPose.status == PoseStatus.DELIVERED,
                )
                .order_by(GeneratedPose.position)
                .limit(1)
            )
            if first_media:
                cover = self.signer.view(await self.db.get(MediaAsset, first_media))
        return PhotoshootOut(
            id=session.id,
            destination_id=session.destination_id,
            reference_profile_ids=await self._profile_ids(session.id),
            participants=session.participants,
            style=session.style,
            category=session.category,
            posture=session.posture,
            max_difficulty=session.max_difficulty,
            orientation=session.orientation,
            accessibility_tags=list(session.accessibility_tags),
            outfit_note=session.outfit_note,
            requested_count=session.requested_count,
            credit_cost=session.requested_count * self.s.credits_per_preview,
            latest_job=GenerationJobSummary.model_validate(latest) if latest else None,
            cover=cover,
            created_at=session.created_at,
        )

    async def create(self, user: User, data: PhotoshootIn) -> PhotoshootOut:
        dest = await self.db.scalar(
            select(Destination).where(
                Destination.id == data.destination_id, Destination.owner_id == user.id
            )
        )
        if dest is None:
            raise not_found("Destination")
        profile_ids = list(dict.fromkeys(data.reference_profile_ids))
        owned = await self.db.scalar(
            select(func.count()).where(
                ReferenceProfile.id.in_(profile_ids), ReferenceProfile.owner_id == user.id
            )
        )
        if owned != len(profile_ids):
            raise not_found("Reference profile")
        if data.requested_count > self.s.generation_max_previews:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                422,
                f"At most {self.s.generation_max_previews} previews per photoshoot",
            )
        session = PhotoshootSession(
            id=uuid7(),
            owner_id=user.id,
            destination_id=dest.id,
            participants=data.participants,
            style=data.style,
            category=data.category,
            posture=data.posture,
            max_difficulty=data.max_difficulty,
            orientation=Orientation(data.orientation),
            accessibility_tags=list(data.accessibility_tags),
            outfit_note=data.outfit_note,
            requested_count=data.requested_count,
        )
        self.db.add(session)
        await self.db.flush()
        await self.db.execute(
            photoshoot_reference_profiles.insert(),
            [{"session_id": session.id, "profile_id": pid} for pid in profile_ids],
        )
        await self.db.commit()
        return await self._session_out(session)

    async def list_for(self, user: User, cursor: str | None, limit: int) -> Page[PhotoshootOut]:
        stmt = select(PhotoshootSession).where(PhotoshootSession.owner_id == user.id)
        rows, next_cursor = await page(self.db, stmt, PhotoshootSession.id, cursor, limit)
        return Page[PhotoshootOut](
            items=[await self._session_out(s) for s in rows], next_cursor=next_cursor
        )

    async def get(self, user: User, session_id: uuid.UUID) -> PhotoshootOut:
        return await self._session_out(await self._owned_session(user, session_id))

    async def delete(self, user: User, session_id: uuid.UUID) -> None:
        """Deletes the session, its previews (from storage too) and instructions."""
        session = await self._owned_session(user, session_id)
        active = await self.db.scalar(
            select(func.count()).where(
                GenerationJob.session_id == session.id,
                GenerationJob.status.not_in(TERMINAL_JOB_STATUSES),
            )
        )
        if active:
            raise AppError(
                ErrorCode.GENERATION_IN_PROGRESS, 409, "Cancel the running generation first"
            )
        media_ids = await self.db.execute(
            select(GeneratedPose.media_id)
            .join(GenerationJob, GenerationJob.id == GeneratedPose.job_id)
            .where(GenerationJob.session_id == session.id, GeneratedPose.media_id.is_not(None))
        )
        media = await media_by_id(self.db, list(media_ids.scalars()))
        await delete_media_assets(self.db, self.storage, list(media.values()))
        await self.db.delete(session)
        await self.db.commit()

    # ---------------------------------------------------------- generation
    async def _job_by_key(self, user: User, key: str) -> GenerationJob | None:
        result = await self.db.execute(
            select(GenerationJob).where(
                GenerationJob.owner_id == user.id, GenerationJob.idempotency_key == key
            )
        )
        return result.scalar_one_or_none()

    async def _spent_today_micros(self) -> int:
        start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        total = await self.db.scalar(
            select(func.coalesce(func.sum(AIProviderUsage.cost_micros_usd), 0)).where(
                AIProviderUsage.created_at >= start
            )
        )
        return int(total or 0)

    async def generate(
        self,
        user: User,
        session_id: uuid.UUID,
        idempotency_key: str | None,
        *,
        pinned_template_id: uuid.UUID | None = None,
    ) -> GenerationJobOut:
        key = validate_idempotency_key(idempotency_key)
        existing = await self._job_by_key(user, key)
        if existing is not None:
            if existing.session_id != session_id:
                raise AppError(
                    ErrorCode.IDEMPOTENCY_CONFLICT,
                    409,
                    "This Idempotency-Key was already used for a different request",
                )
            return await self.job_out(existing)
        if not self.s.feature_flags.get("generation.enabled", False):
            raise AppError(
                ErrorCode.GENERATION_DISABLED, 503, "Preview generation is temporarily unavailable"
            )
        session = await self._owned_session(user, session_id)
        dest = (
            await self.db.get(Destination, session.destination_id)
            if session.destination_id
            else None
        )
        if dest is None:
            raise AppError(ErrorCode.INVALID_STATE, 409, "This photoshoot has no destination")
        if dest.analysis_status is not AnalysisStatus.READY:
            raise AppError(
                ErrorCode.SCENE_ANALYSIS_REQUIRED, 409, "Analyse the destination photo first"
            )
        dest_media = await self.db.get(MediaAsset, dest.media_id)
        if dest_media is None or dest_media.status is not MediaStatus.READY:
            raise AppError(ErrorCode.MEDIA_NOT_READY, 409, "The destination photo is not ready")
        refs = await ReferenceService(self.db, self.s, self.storage).ready_images_for(
            user.id, await self._profile_ids(session.id)
        )
        if not refs:
            raise AppError(
                ErrorCode.REFERENCE_IMAGES_REQUIRED,
                409,
                "Add at least one checked photo to your reference profile",
            )
        # Lock the user's credit account: serialises concurrent generate calls per user.
        await self.credits.ensure_account(user)
        active = await self.db.scalar(
            select(func.count()).where(
                GenerationJob.owner_id == user.id,
                GenerationJob.status.not_in(TERMINAL_JOB_STATUSES),
            )
        )
        if active:
            raise AppError(ErrorCode.GENERATION_IN_PROGRESS, 409, "A generation is already running")
        if await self._spent_today_micros() >= self.s.ai_daily_budget_micros_usd:
            raise AppError(
                ErrorCode.AI_BUDGET_EXHAUSTED,
                503,
                "Preview generation is paused for today; please try again later",
            )
        if self.rl:
            await self.rl.hit(
                "generate",
                str(user.id),
                limit=self.s.rl_generations_per_user_per_hour,
                window_seconds=3600,
            )

        templates = list(
            (
                await self.db.execute(select(PoseTemplate).where(PoseTemplate.active.is_(True)))
            ).scalars()
        )
        job_id = uuid7()
        if pinned_template_id is not None:
            chosen = [t for t in templates if t.id == pinned_template_id]
        else:
            analysis = await self.db.scalar(
                select(SceneAnalysis).where(SceneAnalysis.destination_id == dest.id)
            )
            scene = SceneAnalysisResult.model_validate(analysis.result) if analysis else None
            chosen = plan_poses(templates, session, scene, session.requested_count, str(job_id))
        if not chosen:
            raise AppError(
                ErrorCode.NO_MATCHING_POSES,
                422,
                "No poses match these settings",
                "Try allowing more difficulty levels or fewer accessibility filters.",
            )
        cost = len(chosen) * self.s.credits_per_preview
        job = GenerationJob(
            id=job_id,
            owner_id=user.id,
            session_id=session.id,
            idempotency_key=key,
            requested_count=len(chosen),
            credits_reserved=cost,
            provider=self.provider_name,
        )
        self.db.add(job)
        await self.db.flush()
        for position, template in enumerate(chosen):
            self.db.add(
                GeneratedPose(
                    job_id=job.id, owner_id=user.id, template_id=template.id, position=position
                )
            )
        try:
            await self.credits.reserve(user, cost, job.id)
            await self.db.commit()
        except IntegrityError:
            await self.db.rollback()
            raced = await self._job_by_key(user, key)
            if raced is None:
                raise
            return await self.job_out(raced)
        except AppError:
            await self.db.rollback()
            raise
        if self.tasks:
            self.tasks.enqueue(GENERATE_TASK, job_id=str(job.id))
        return await self.job_out(job)

    async def _owned_job(self, user: User, job_id: uuid.UUID) -> GenerationJob:
        result = await self.db.execute(
            select(GenerationJob).where(
                GenerationJob.id == job_id, GenerationJob.owner_id == user.id
            )
        )
        job = result.scalar_one_or_none()
        if job is None:
            raise not_found("Generation job")
        return job

    async def get_job(self, user: User, job_id: uuid.UUID) -> GenerationJobOut:
        return await self.job_out(await self._owned_job(user, job_id))

    async def cancel(self, user: User, job_id: uuid.UUID) -> GenerationJobOut:
        job = await self._owned_job(user, job_id)
        await self.db.refresh(job, with_for_update=True)
        if job.status in TERMINAL_JOB_STATUSES:
            return await self.job_out(job)
        job.cancel_requested_at = job.cancel_requested_at or utcnow()
        if job.status is JobStatus.QUEUED:
            # Not picked up yet: cancel synchronously and refund everything.
            poses = await self.db.execute(
                select(GeneratedPose).where(GeneratedPose.job_id == job.id).with_for_update()
            )
            for pose in poses.scalars():
                if pose.credit_state is CreditState.RESERVED:
                    await self.credits.release_pose(user.id, job.id, pose.id, "cancelled")
                    pose.credit_state = CreditState.RELEASED
                pose.status = PoseStatus.CANCELLED
            job.status = JobStatus.CANCELLED
            job.stage = JobStage.DONE
            job.finished_at = utcnow()
        await self.db.commit()
        return await self.job_out(job)

    async def regenerate(
        self, user: User, pose_id: uuid.UUID, idempotency_key: str | None
    ) -> GenerationJobOut:
        pose = await self._owned_pose(user, pose_id)
        if pose.status not in (PoseStatus.DELIVERED, PoseStatus.FAILED):
            raise AppError(ErrorCode.INVALID_STATE, 409, "This pose is still being created")
        if pose.template_id is None:
            raise AppError(ErrorCode.INVALID_STATE, 409, "This pose can no longer be regenerated")
        job = await self.db.get(GenerationJob, pose.job_id)
        assert job is not None  # noqa: S101 - FK guarantees it
        return await self.generate(
            user, job.session_id, idempotency_key, pinned_template_id=pose.template_id
        )

    # ----------------------------------------------------- views & gallery
    async def _favorite_pose_ids(self, user_id: uuid.UUID) -> set[uuid.UUID]:
        rows = await self.db.execute(
            select(FavoritePose.generated_pose_id).where(
                FavoritePose.user_id == user_id, FavoritePose.generated_pose_id.is_not(None)
            )
        )
        return {r for r in rows.scalars() if r is not None}

    async def _pose_views(
        self, poses: list[GeneratedPose], user_id: uuid.UUID
    ) -> list[GeneratedPoseOut]:
        media = await media_by_id(self.db, [p.media_id for p in poses])
        template_ids = {p.template_id for p in poses if p.template_id}
        titles: dict[uuid.UUID, str] = {}
        if template_ids:
            rows = await self.db.execute(
                select(PoseTemplate.id, PoseTemplate.title).where(PoseTemplate.id.in_(template_ids))
            )
            titles = {tid: title for tid, title in rows.all()}
        favorites = await self._favorite_pose_ids(user_id)
        return [
            GeneratedPoseOut(
                id=p.id,
                job_id=p.job_id,
                position=p.position,
                status=p.status,
                error_code=p.error_code,
                template_id=p.template_id,
                title=titles.get(p.template_id) if p.template_id else None,
                preview=self.signer.view(media.get(p.media_id)) if p.media_id else None,
                is_ai_generated=True,
                is_mock=(p.provider or "") == "mock",
                provider=p.provider,
                is_favorite=p.id in favorites,
                delivered_at=p.delivered_at,
            )
            for p in poses
        ]

    async def job_out(self, job: GenerationJob) -> GenerationJobOut:
        poses = list(
            (
                await self.db.execute(
                    select(GeneratedPose)
                    .where(GeneratedPose.job_id == job.id)
                    .order_by(GeneratedPose.position)
                )
            ).scalars()
        )
        per = self.s.credits_per_preview
        return GenerationJobOut(
            id=job.id,
            session_id=job.session_id,
            status=job.status,
            stage=job.stage,
            requested_count=job.requested_count,
            delivered_count=job.delivered_count,
            failed_count=job.failed_count,
            created_at=job.created_at,
            updated_at=job.updated_at,
            error_code=job.error_code,
            provider=job.provider,
            is_mock=job.provider == "mock",
            cancel_requested=job.cancel_requested_at is not None,
            credits=CreditsSummary(
                reserved=job.credits_reserved,
                settled=per * sum(p.credit_state is CreditState.SETTLED for p in poses),
                refunded=per * sum(p.credit_state is CreditState.RELEASED for p in poses),
            ),
            poses=await self._pose_views(poses, job.owner_id),
        )

    async def _owned_pose(self, user: User, pose_id: uuid.UUID) -> GeneratedPose:
        result = await self.db.execute(
            select(GeneratedPose).where(
                GeneratedPose.id == pose_id, GeneratedPose.owner_id == user.id
            )
        )
        pose = result.scalar_one_or_none()
        if pose is None:
            raise not_found("Pose")
        return pose

    async def gallery(
        self, user: User, cursor: str | None, limit: int, favorites_only: bool
    ) -> Page[GeneratedPoseOut]:
        stmt = select(GeneratedPose).where(
            GeneratedPose.owner_id == user.id, GeneratedPose.status == PoseStatus.DELIVERED
        )
        if favorites_only:
            stmt = stmt.where(
                GeneratedPose.id.in_(
                    select(FavoritePose.generated_pose_id).where(FavoritePose.user_id == user.id)
                )
            )
        rows, next_cursor = await page(self.db, stmt, GeneratedPose.id, cursor, limit)
        return Page[GeneratedPoseOut](
            items=await self._pose_views(rows, user.id), next_cursor=next_cursor
        )

    async def pose_detail(self, user: User, pose_id: uuid.UUID) -> PoseDetailOut:
        pose = await self._owned_pose(user, pose_id)
        view = (await self._pose_views([pose], user.id))[0]
        job = await self.db.get(GenerationJob, pose.job_id)
        assert job is not None  # noqa: S101 - FK guarantees it
        instruction = await self.db.scalar(
            select(PoseInstruction).where(PoseInstruction.pose_id == pose.id)
        )
        template = await self.db.get(PoseTemplate, pose.template_id) if pose.template_id else None
        return PoseDetailOut(
            **view.model_dump(),
            session_id=job.session_id,
            instructions=(
                PoseInstructionsContent.model_validate(instruction.content) if instruction else None
            ),
            target_keypoints=pose.target_keypoints,
            template=PoseTemplateOut.model_validate(template) if template else None,
        )

    async def set_pose_favorite(self, user: User, pose_id: uuid.UUID, on: bool) -> None:
        pose = await self._owned_pose(user, pose_id)
        if on and pose.status is not PoseStatus.DELIVERED:
            raise AppError(ErrorCode.INVALID_STATE, 409, "Only finished poses can be saved")
        await set_favorite(self.db, user, generated_pose_id=pose.id, on=on)
