"""In-process task queue for the dev server (replaces Celery + Redis broker locally)."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from sqlalchemy import select, update

from app.core.container import Container
from app.models.destination import AnalysisStatus, Destination
from app.models.media import MediaAsset, MediaStatus
from app.models.photoshoot import TERMINAL_JOB_STATUSES, GenerationJob
from app.services.destination_service import ANALYZE_TASK
from app.services.generation_worker import recover_stuck_jobs
from app.services.media_service import VALIDATE_TASK
from app.services.photoshoot_service import GENERATE_TASK
from app.workers.tasks.ai import _analyze, _generate
from app.workers.tasks.media import _validate

log = structlog.get_logger(__name__)

Handler = Callable[..., Awaitable[Any]]
HANDLERS: dict[str, Handler] = {
    VALIDATE_TASK: _validate,
    ANALYZE_TASK: _analyze,
    GENERATE_TASK: _generate,
}


class InlineTaskQueue:
    """Runs the same task coroutines the Celery workers run, inside the API's event loop."""

    def __init__(self, concurrency: int = 2) -> None:
        self._slots = asyncio.Semaphore(concurrency)
        self._running: set[asyncio.Task[None]] = set()
        self.container: Container | None = None

    def enqueue(self, task_name: str, **kwargs: Any) -> None:
        task = asyncio.get_running_loop().create_task(self._run(task_name, kwargs))
        self._running.add(task)
        task.add_done_callback(self._running.discard)

    async def _run(self, task_name: str, kwargs: dict[str, Any]) -> None:
        assert self.container is not None  # noqa: S101 - set at startup
        async with self._slots:
            try:
                await HANDLERS[task_name](self.container, *kwargs.values())
            except Exception:
                log.exception("dev_task_failed", task=task_name)

    async def drain(self) -> None:
        while self._running:
            await asyncio.gather(*self._running)

    async def shutdown(self) -> None:
        for task in list(self._running):
            task.cancel()
        await asyncio.gather(*self._running, return_exceptions=True)


async def resume_interrupted(container: Container) -> int:
    """In-process tasks vanish on restart, so re-queue whatever was unfinished."""
    async with container.sessionmaker() as db:
        media = await db.execute(
            select(MediaAsset.id).where(MediaAsset.status == MediaStatus.PROCESSING)
        )
        scenes = await db.execute(
            select(Destination.id).where(Destination.analysis_status == AnalysisStatus.PENDING)
        )
        unfinished = GenerationJob.status.not_in(TERMINAL_JOB_STATUSES)
        # This is the only worker process, so no heartbeat can belong to a live one.
        await db.execute(update(GenerationJob).where(unfinished).values(heartbeat_at=None))
        jobs = await db.execute(select(GenerationJob.id).where(unfinished))
        media_ids, scene_ids, job_ids = (list(r.scalars()) for r in (media, scenes, jobs))
        await db.commit()
    for media_id in media_ids:
        container.tasks.enqueue(VALIDATE_TASK, media_id=str(media_id))
    for destination_id in scene_ids:
        container.tasks.enqueue(ANALYZE_TASK, destination_id=str(destination_id), locale="en")
    for job_id in job_ids:
        container.tasks.enqueue(GENERATE_TASK, job_id=str(job_id))
    return len(media_ids) + len(scene_ids) + len(job_ids)


async def maintenance_loop(container: Container, interval_seconds: float = 300) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            async with container.sessionmaker() as db:
                await recover_stuck_jobs(db, container.settings, container.tasks)
        except Exception:
            log.exception("dev_maintenance_failed")
