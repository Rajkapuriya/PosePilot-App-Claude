import uuid
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError
from sqlalchemy.exc import OperationalError

from app.core.container import Container
from app.services.media_service import VALIDATE_TASK, process_uploaded_media
from app.workers.celery_app import celery_app
from app.workers.tasks import run_async


async def _validate(container: Container, media_id: str) -> str:
    async with container.sessionmaker() as db:
        status = await process_uploaded_media(
            db, container.settings, container.storage, container.moderation, uuid.UUID(media_id)
        )
    return status.value


@celery_app.task(
    name=VALIDATE_TASK,
    bind=True,
    autoretry_for=(BotoCoreError, ClientError, OperationalError, ConnectionError),
    retry_backoff=True,
    retry_backoff_max=300,
    retry_jitter=True,
    max_retries=5,
)
def validate_media(self: Any, media_id: str) -> str:
    result: str = run_async(_validate, media_id)
    return result
