from typing import Any

import structlog

from app.core.container import Container
from app.services.credit_service import find_ledger_drift
from app.services.generation_worker import recover_stuck_jobs
from app.workers.celery_app import celery_app
from app.workers.tasks import run_async

RECOVER_TASK = "maintenance.recover_generation_jobs"
RECONCILE_TASK = "maintenance.reconcile_credits"

log = structlog.get_logger(__name__)


async def _recover(container: Container) -> int:
    async with container.sessionmaker() as db:
        return await recover_stuck_jobs(db, container.settings, container.tasks)


@celery_app.task(name=RECOVER_TASK, bind=True)
def recover_generation_jobs(self: Any) -> int:
    result: int = run_async(_recover)
    return result


async def _reconcile(container: Container) -> int:
    async with container.sessionmaker() as db:
        drift = await find_ledger_drift(db)
    for user_id, balance, ledger in drift:
        # Alerting hooks into this event; no automatic correction (needs human review).
        log.error("credit_ledger_drift", user_id=str(user_id), balance=balance, ledger=ledger)
    return len(drift)


@celery_app.task(name=RECONCILE_TASK, bind=True)
def reconcile_credits(self: Any) -> int:
    result: int = run_async(_reconcile)
    return result
