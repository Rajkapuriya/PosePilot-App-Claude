"""FastAPI dependencies: container, DB session, request meta, authentication & gates."""

import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.container import Container
from app.core.errors import AppError, ErrorCode, forbidden, unauthorized
from app.core.ids import utcnow
from app.models.consent import REQUIRED_ACCOUNT_PURPOSES, ConsentPurpose
from app.models.user import User, UserSession, UserStatus
from app.security.tokens import decode_access_token, pseudonymize
from app.services.audit import RequestMeta
from app.services.consent_service import ConsentService

_bearer = HTTPBearer(auto_error=False)


def get_container(request: Request) -> Container:
    container: Container = request.app.state.container
    return container


ContainerDep = Annotated[Container, Depends(get_container)]


async def get_db(container: ContainerDep) -> AsyncIterator[AsyncSession]:
    async with container.sessionmaker() as session:
        yield session


DbDep = Annotated[AsyncSession, Depends(get_db)]


def get_request_meta(request: Request, container: ContainerDep) -> RequestMeta:
    ip = request.client.host if request.client else None
    return RequestMeta(
        ip_hash=pseudonymize(container.settings, ip),
        user_agent=request.headers.get("user-agent"),
    )


MetaDep = Annotated[RequestMeta, Depends(get_request_meta)]


@dataclass(frozen=True, slots=True)
class AuthContext:
    user: User
    session_id: uuid.UUID


async def get_auth(
    container: ContainerDep,
    db: DbDep,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> AuthContext:
    if creds is None or creds.scheme.lower() != "bearer":
        raise unauthorized()
    claims = decode_access_token(container.settings, creds.credentials, "mobile")
    # Session check makes logout / logout-all / reuse-revocation effective immediately.
    session = await db.get(UserSession, claims.session_id)
    if (
        session is None
        or session.user_id != claims.user_id
        or session.revoked_at is not None
        or session.expires_at <= utcnow()
    ):
        raise unauthorized(ErrorCode.SESSION_REVOKED, "Session is no longer valid")
    user = await db.get(User, claims.user_id)
    if user is None or user.status is not UserStatus.ACTIVE:
        raise unauthorized()
    return AuthContext(user=user, session_id=session.id)


AuthDep = Annotated[AuthContext, Depends(get_auth)]


async def get_member(auth: AuthDep, db: DbDep) -> AuthContext:
    """An eligible account: adult attestation + current Terms & Privacy consent."""
    if auth.user.age_attested_at is None:
        raise forbidden(ErrorCode.AGE_ATTESTATION_REQUIRED, "Confirm you are 18 or older")
    if not await ConsentService(db).has_valid(auth.user, REQUIRED_ACCOUNT_PURPOSES):
        raise AppError(ErrorCode.CONSENT_REQUIRED, 403, "Please review and accept the latest terms")
    return auth


MemberDep = Annotated[AuthContext, Depends(get_member)]


def require_consent(
    *purposes: ConsentPurpose,
) -> Callable[[AuthContext, AsyncSession], Awaitable[AuthContext]]:
    async def _dep(auth: MemberDep, db: DbDep) -> AuthContext:
        if not await ConsentService(db).has_valid(auth.user, purposes):
            raise AppError(
                ErrorCode.CONSENT_REQUIRED,
                403,
                "Additional consent is required for this feature",
                detail=",".join(p.value for p in purposes),
            )
        return auth

    return _dep
