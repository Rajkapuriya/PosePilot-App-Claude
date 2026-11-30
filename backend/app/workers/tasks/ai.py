import uuid
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError
from sqlalchemy.exc import OperationalError

from app.core.container import Container
from app.services.destination_service import ANALYZE_TASK, run_scene_analysis
from app.services.generation_worker import GenerationRunner, PipelineDeps
from app.services.photoshoot_service import GENERATE_TASK
from app.workers.celery_app import celery_app
from app.workers.tasks import run_async

TRANSIENT = (BotoCoreError, ClientError, OperationalError, ConnectionError)


async def _analyze(container: Container, destination_id: str, locale: str) -> str:
    async with container.sessionmaker() as db:
        status = await run_scene_analysis(
            db, container.storage, container.ai, uuid.UUID(destination_id), locale
        )
    return status.value


async def _generate(container: Container, job_id: str) -> str:
    deps = PipelineDeps(
        settings=container.settings,
        storage=container.storage,
        moderation=container.moderation,
        ai=container.ai,
    )
    async with container.sessionmaker() as db:
        status = await GenerationRunner(db, deps).run(uuid.UUID(job_id))
    return status.value if status else "skipped"


@celery_app.task(
    name=ANALYZE_TASK,
    bind=True,
    autoretry_for=TRANSIENT,
    retry_backoff=True,
    retry_backoff_max=120,
    retry_jitter=True,
    max_retries=3,
)
def analyze_scene(self: Any, destination_id: str, locale: str = "en") -> str:
    result: str = run_async(_analyze, destination_id, locale)
    return result


@celery_app.task(
    name=GENERATE_TASK,
    bind=True,
    autoretry_for=TRANSIENT,
    retry_backoff=True,
    retry_backoff_max=120,
    retry_jitter=True,
    max_retries=3,
    time_limit=1800,
    soft_time_limit=1700,
)
def generate_job(self: Any, job_id: str) -> str:
    """Resumable: completed poses are skipped, so retries never double-charge."""
    result: str = run_async(_generate, job_id)
    return result
