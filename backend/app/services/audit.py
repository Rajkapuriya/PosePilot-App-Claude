import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog


@dataclass(frozen=True, slots=True)
class RequestMeta:
    """Pseudonymised request context; raw IPs are never persisted."""

    ip_hash: str | None
    user_agent: str | None


def record_audit(
    db: AsyncSession,
    action: str,
    *,
    actor_id: uuid.UUID | None,
    actor_role: str | None = None,
    target_type: str | None = None,
    target_id: str | uuid.UUID | None = None,
    meta: RequestMeta | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    db.add(
        AuditLog(
            actor_id=actor_id,
            actor_role=actor_role,
            action=action,
            target_type=target_type,
            target_id=str(target_id) if target_id is not None else None,
            ip_hash=meta.ip_hash if meta else None,
            details=details or {},
        )
    )
