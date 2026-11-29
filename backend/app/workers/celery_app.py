from celery import Celery

from app.core.config import get_settings

_settings = get_settings()

celery_app = Celery("posepilot", broker=_settings.celery_broker_url, include=["app.workers.tasks"])
celery_app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_time_limit=300,
    task_soft_time_limit=240,
    task_default_queue="default",
    task_routes={
        "media.*": {"queue": "media"},
        "ai.*": {"queue": "ai"},
        "notify.*": {"queue": "notify"},
        "maintenance.*": {"queue": "maintenance"},
    },
    task_serializer="json",
    accept_content=["json"],
    result_backend=None,
    broker_connection_retry_on_startup=True,
    timezone="UTC",
    beat_schedule={
        "recover-generation-jobs": {
            "task": "maintenance.recover_generation_jobs",
            "schedule": 300.0,
        },
        "reconcile-credits": {
            "task": "maintenance.reconcile_credits",
            "schedule": 24 * 3600.0,
        },
    },
)
