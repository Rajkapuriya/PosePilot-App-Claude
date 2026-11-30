"""Generation pipeline executed by the `ai` Celery queue.

Guarantees (tested with fault injection):
- Each pose is delivered and its credit settled in ONE transaction; every pose that is not
  delivered has its credit released. Ledger idempotency keys make retries safe.
- Cancellation is checked before every pose. Consent withdrawal or a missing input fails the
  job and refunds everything.
- A crashed worker leaves a stale heartbeat; `recover_stuck_jobs` re-queues the job, which
  resumes from the first unfinished pose (bounded by `generation_max_run_attempts`).
"""

import asyncio
import hashlib
import time
import uuid
from dataclasses import dataclass
from datetime import timedelta

import structlog
from pydantic import ValidationError
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.ids import utcnow, uuid7
from app.models.consent import ConsentPurpose
from app.models.credits import AIProviderUsage
from app.models.destination import Destination, SceneAnalysis
from app.models.media import MediaAsset, MediaKind, MediaStatus
from app.models.photoshoot import (
    TERMINAL_JOB_STATUSES,
    TERMINAL_POSE_STATUSES,
    CreditState,
    GeneratedPose,
    GenerationJob,
    JobStage,
    JobStatus,
    PhotoshootSession,
    PoseInstruction,
    PoseStatus,
)
from app.models.pose import PoseTemplate
from app.models.user import User, UserStatus
from app.providers.ai.instructions import compose_instructions
from app.providers.ai.ports import (
    AIProviders,
    CallMeta,
    ImageInput,
    InstructionRequest,
    PoseSpec,
    ProviderError,
    ProviderPolicyError,
    ProviderTransientError,
    RenderRequest,
)
from app.providers.moderation import ModerationService
from app.providers.storage import ObjectStorage
from app.providers.tasks import TaskQueue
from app.schemas.ai import INSTRUCTIONS_SCHEMA_VERSION, PoseInstructionsContent, SceneAnalysisResult
from app.services.consent_service import ConsentService
from app.services.credit_service import CreditService
from app.services.media_service import storage_key
from app.services.reference_service import ReferenceService
from app.utils.images import ImageRejectedError, sanitize_image

log = structlog.get_logger(__name__)

MAX_REFERENCE_IMAGES_SENT = 4


@dataclass
class PipelineDeps:
    settings: Settings
    storage: ObjectStorage
    moderation: ModerationService
    ai: AIProviders
    retry_backoff_seconds: float = 2.0


@dataclass
class _Inputs:
    user: User
    session: PhotoshootSession
    scene: ImageInput
    scene_analysis: SceneAnalysisResult | None
    references: list[ImageInput]


class GenerationRunner:
    def __init__(self, db: AsyncSession, deps: PipelineDeps) -> None:
        self.db = db
        self.d = deps
        self.credits = CreditService(db, deps.settings)

    # ------------------------------------------------------------- helpers
    def _usage(
        self, job: GenerationJob, pose: GeneratedPose | None, meta: CallMeta, op: str,
        outcome: str, started: float,
    ) -> None:  # fmt: skip
        self.db.add(
            AIProviderUsage(
                job_id=job.id,
                pose_id=pose.id if pose else None,
                provider=meta.provider,
                model=meta.model,
                operation=op,
                outcome=outcome,
                latency_ms=int((time.perf_counter() - started) * 1000),
                cost_micros_usd=meta.cost_micros_usd if outcome == "ok" else 0,
            )
        )

    async def _release(self, job: GenerationJob, pose: GeneratedPose, reason: str) -> None:
        if pose.credit_state is CreditState.RESERVED:
            await self.credits.release_pose(job.owner_id, job.id, pose.id, reason)
            pose.credit_state = CreditState.RELEASED

    async def _fail_pose(self, job: GenerationJob, pose: GeneratedPose, code: str) -> None:
        pose.status = PoseStatus.FAILED
        pose.error_code = code[:48]
        await self._release(job, pose, f"refund:{code}")
        job.failed_count += 1
        job.heartbeat_at = utcnow()
        await self.db.commit()
        log.info("pose_failed", job_id=str(job.id), pose_id=str(pose.id), code=code)

    async def _poses(self, job: GenerationJob) -> list[GeneratedPose]:
        rows = await self.db.execute(
            select(GeneratedPose)
            .where(GeneratedPose.job_id == job.id)
            .order_by(GeneratedPose.position)
            .execution_options(populate_existing=True)
        )
        return list(rows.scalars())

    async def _finish(self, job: GenerationJob, error_code: str | None = None) -> JobStatus:
        cancelled = job.cancel_requested_at is not None
        for pose in await self._poses(job):
            if pose.status in TERMINAL_POSE_STATUSES:
                continue
            if cancelled and error_code is None:
                pose.status = PoseStatus.CANCELLED
                await self._release(job, pose, "cancelled")
            else:
                pose.status = PoseStatus.FAILED
                pose.error_code = error_code or "not_rendered"
                await self._release(job, pose, f"refund:{pose.error_code}")
                job.failed_count += 1
        if error_code:
            job.status, job.error_code = JobStatus.FAILED, error_code
        elif cancelled:
            job.status = JobStatus.CANCELLED
        else:
            job.status = JobStatus.COMPLETED if job.delivered_count > 0 else JobStatus.FAILED
            if job.delivered_count == 0:
                job.error_code = "no_previews_delivered"
        job.stage = JobStage.DONE
        job.finished_at = utcnow()
        await self.db.commit()
        log.info(
            "generation_finished",
            job_id=str(job.id),
            status=job.status.value,
            delivered=job.delivered_count,
            failed=job.failed_count,
        )
        return job.status

    # -------------------------------------------------------------- stages
    async def _claim(self, job_id: uuid.UUID) -> GenerationJob | None:
        job = await self.db.get(GenerationJob, job_id, with_for_update=True)
        if job is None or job.status in TERMINAL_JOB_STATUSES:
            await self.db.rollback()
            return None
        stale_before = utcnow() - timedelta(seconds=self.d.settings.generation_stale_after_seconds)
        if (
            job.status is JobStatus.RUNNING
            and job.heartbeat_at is not None
            and job.heartbeat_at > stale_before
        ):
            await self.db.rollback()  # another worker is actively processing it
            return None
        job.status = JobStatus.RUNNING
        job.stage = JobStage.VALIDATING
        job.started_at = job.started_at or utcnow()
        job.heartbeat_at = utcnow()
        job.run_attempts += 1
        await self.db.commit()
        return job

    async def _load_inputs(self, job: GenerationJob) -> _Inputs | str:
        """Re-check everything at execution time; returns an error code on failure."""
        user = await self.db.get(User, job.owner_id)
        if user is None or user.status is not UserStatus.ACTIVE:
            return "account_unavailable"
        consents = ConsentService(self.db)
        if not await consents.has_valid(
            user, (ConsentPurpose.IMAGE_PROCESSING, ConsentPurpose.AI_GENERATION)
        ):
            return "consent_withdrawn"
        session = await self.db.get(PhotoshootSession, job.session_id)
        if session is None or session.destination_id is None:
            return "destination_unavailable"
        dest = await self.db.get(Destination, session.destination_id)
        media = await self.db.get(MediaAsset, dest.media_id) if dest else None
        if dest is None or media is None or media.status is not MediaStatus.READY:
            return "destination_unavailable"
        from app.models.photoshoot import photoshoot_reference_profiles as link

        profile_ids = list(
            (
                await self.db.execute(
                    select(link.c.profile_id).where(link.c.session_id == session.id)
                )
            ).scalars()
        )
        ref_assets = await ReferenceService(
            self.db, self.d.settings, self.d.storage
        ).ready_images_for(user.id, profile_ids)
        if not ref_assets:
            return "references_unavailable"
        analysis = await self.db.scalar(
            select(SceneAnalysis).where(SceneAnalysis.destination_id == dest.id)
        )
        storage = self.d.storage
        scene_bytes = await storage.get_bytes(media.storage_key)
        refs = [
            ImageInput(
                await storage.get_bytes(a.storage_key), a.content_type or "image/jpeg", "reference"
            )
            for a in ref_assets[:MAX_REFERENCE_IMAGES_SENT]
        ]
        return _Inputs(
            user=user,
            session=session,
            scene=ImageInput(scene_bytes, media.content_type or "image/jpeg", "scene"),
            scene_analysis=(
                SceneAnalysisResult.model_validate(analysis.result) if analysis else None
            ),
            references=refs,
        )

    def _spec(self, template: PoseTemplate, inputs: _Inputs) -> PoseSpec:
        return PoseSpec(
            slug=template.slug,
            title=template.title,
            description=template.description,
            posture=template.posture.value,
            participants=inputs.session.participants,
            keypoints=template.target_keypoints,
            style=inputs.session.style,
            orientation=inputs.session.orientation.value
            if inputs.session.orientation.value != "any"
            else "portrait",
            outfit_note=inputs.session.outfit_note,
        )

    async def _instructions(
        self, job: GenerationJob, pose: GeneratedPose, template: PoseTemplate, spec: PoseSpec,
        inputs: _Inputs,
    ) -> tuple[PoseInstructionsContent, str]:  # fmt: skip
        req = InstructionRequest(
            pose=spec,
            guidance=template.guidance,
            scene=inputs.scene_analysis,
            locale=inputs.user.locale,
            setup_minutes=template.setup_minutes,
            safety_tags=list(template.safety_tags),
        )
        started = time.perf_counter()
        try:
            out = await self.d.ai.writer.write(req)
            content = PoseInstructionsContent.model_validate(out.content.model_dump())
            self._usage(job, pose, out.meta, "instructions", "ok", started)
            return content, out.meta.provider
        except (ProviderError, ValidationError) as exc:
            # Fail closed to the deterministic, schema-valid composer.
            meta = CallMeta(self.d.ai.name, "unknown")
            self._usage(
                job, pose, meta, "instructions", getattr(exc, "code", "invalid_output"), started
            )
            return compose_instructions(req), "composer"

    async def _render_pose(self, job: GenerationJob, pose: GeneratedPose, inputs: _Inputs) -> None:
        s = self.d.settings
        template = await self.db.get(PoseTemplate, pose.template_id) if pose.template_id else None
        if template is None:
            await self._fail_pose(job, pose, "template_unavailable")
            return
        spec = self._spec(template, inputs)
        pose.status = PoseStatus.RENDERING
        job.heartbeat_at = utcnow()
        await self.db.commit()

        last_error = "not_rendered"
        while pose.attempt_count < s.generation_max_attempts_per_pose:
            pose.attempt_count += 1
            seed = int(
                hashlib.sha256(f"{pose.id}:{pose.attempt_count}".encode()).hexdigest()[:8], 16
            )
            request = RenderRequest(
                references=inputs.references, scene=inputs.scene, pose=spec,
                position=pose.position, seed=seed,
            )  # fmt: skip
            started = time.perf_counter()
            try:
                rendered = await self.d.ai.generator.render(request)
            except ProviderTransientError as exc:
                self._usage(
                    job, pose, CallMeta(self.d.ai.name, "unknown"), "render", exc.code, started
                )
                last_error = exc.code
                await self.db.commit()
                if self.d.retry_backoff_seconds:
                    await asyncio.sleep(self.d.retry_backoff_seconds * pose.attempt_count)
                continue
            except ProviderPolicyError as exc:
                self._usage(
                    job, pose, CallMeta(self.d.ai.name, "unknown"), "render", exc.code, started
                )
                await self._fail_pose(job, pose, "policy")
                return
            except ProviderError as exc:
                self._usage(
                    job, pose, CallMeta(self.d.ai.name, "unknown"), "render", exc.code, started
                )
                await self._fail_pose(job, pose, "provider_error")
                return
            self._usage(job, pose, rendered.meta, "render", "ok", started)

            # Re-encode provider output: validates it is an image and strips any metadata.
            try:
                clean = await asyncio.to_thread(
                    sanitize_image,
                    rendered.data,
                    max_pixels=s.max_image_pixels,
                    max_dimension=s.max_stored_dimension,
                    min_short_side=256,
                )
            except ImageRejectedError:
                last_error = "invalid_output"
                await self.db.commit()
                continue
            verdict = await self.d.moderation.moderate_image(clean.data, clean.content_type)
            if not verdict.allowed:
                await self._fail_pose(job, pose, "policy")
                return
            started = time.perf_counter()
            judged = await self.d.ai.judge.judge(rendered, request)
            self._usage(
                job,
                pose,
                judged.meta,
                "quality_check",
                "ok" if judged.accepted else "rejected",
                started,
            )
            if not judged.accepted:
                last_error = "quality_rejected"
                await self.db.commit()
                continue

            content, writer = await self._instructions(job, pose, template, spec, inputs)
            media_id = uuid7()
            key = storage_key(job.owner_id, MediaKind.GENERATED, media_id)
            await self.d.storage.put_bytes(key, clean.data, content_type=clean.content_type)
            self.db.add(
                MediaAsset(
                    id=media_id,
                    owner_id=job.owner_id,
                    kind=MediaKind.GENERATED,
                    status=MediaStatus.READY,
                    storage_key=key,
                    declared_content_type=clean.content_type,
                    content_type=clean.content_type,
                    byte_size=len(clean.data),
                    width=clean.width,
                    height=clean.height,
                    sha256=hashlib.sha256(clean.data).hexdigest(),
                    is_ai_generated=True,
                    quality={
                        "provenance": {
                            "provider": rendered.meta.provider,
                            "model": rendered.meta.model,
                            "job_id": str(job.id),
                            "generated_at": utcnow().isoformat(),
                        }
                    },
                    moderation={"provider": verdict.provider, "allowed": True},
                    processed_at=utcnow(),
                )
            )
            await self.db.flush()
            self.db.add(
                PoseInstruction(
                    pose_id=pose.id,
                    locale=content.locale,
                    schema_version=INSTRUCTIONS_SCHEMA_VERSION,
                    provider=writer,
                    content=content.model_dump(mode="json"),
                )
            )
            pose.media_id = media_id
            pose.status = PoseStatus.DELIVERED
            pose.delivered_at = utcnow()
            pose.provider, pose.model = rendered.meta.provider, rendered.meta.model
            pose.quality = {"judge_reasons": judged.reasons, "judge_scores": judged.scores}
            pose.target_keypoints = {**template.target_keypoints, "source": "template"}
            await self.credits.settle_pose(job.owner_id, job.id, pose.id)
            pose.credit_state = CreditState.SETTLED
            job.delivered_count += 1
            job.heartbeat_at = utcnow()
            await self.db.commit()  # delivery + settlement are atomic
            return
        await self._fail_pose(job, pose, last_error)

    async def run(self, job_id: uuid.UUID) -> JobStatus | None:
        job = await self._claim(job_id)
        if job is None:
            return None
        if job.run_attempts > self.d.settings.generation_max_run_attempts:
            return await self._finish(job, "too_many_attempts")
        if job.cancel_requested_at is not None:
            return await self._finish(job)
        inputs = await self._load_inputs(job)
        if isinstance(inputs, str):
            return await self._finish(job, inputs)
        job.stage = JobStage.RENDERING
        await self.db.commit()
        for pose in await self._poses(job):
            if pose.status in TERMINAL_POSE_STATUSES:
                continue
            await self.db.refresh(job, ["cancel_requested_at"])
            if job.cancel_requested_at is not None:
                break
            await self._render_pose(job, pose, inputs)
        return await self._finish(job)


async def recover_stuck_jobs(db: AsyncSession, settings: Settings, tasks: TaskQueue) -> int:
    """Maintenance: re-queue jobs whose worker vanished (stale heartbeat / never started)."""
    stale_before = utcnow() - timedelta(seconds=settings.generation_stale_after_seconds)
    rows = await db.execute(
        select(GenerationJob.id).where(
            or_(
                (GenerationJob.status == JobStatus.QUEUED)
                & (GenerationJob.created_at < stale_before),
                (GenerationJob.status == JobStatus.RUNNING)
                & (GenerationJob.heartbeat_at < stale_before),
            )
        )
    )
    ids = list(rows.scalars())
    for job_id in ids:
        tasks.enqueue("ai.generate_job", job_id=str(job_id))
    if ids:
        log.warning("generation_jobs_requeued", count=len(ids))
    return len(ids)
