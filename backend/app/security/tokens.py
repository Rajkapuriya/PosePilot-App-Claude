"""Access JWTs (short-lived) and opaque high-entropy tokens (refresh, email, reset)."""

import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

import jwt

from app.core.config import Settings
from app.core.errors import ErrorCode, unauthorized

Audience = Literal["mobile", "admin"]
_ALGORITHM = "HS256"


@dataclass(frozen=True, slots=True)
class AccessClaims:
    user_id: uuid.UUID
    session_id: uuid.UUID
    role: str
    audience: Audience


def create_access_token(
    settings: Settings,
    *,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    role: str,
    audience: Audience = "mobile",
) -> tuple[str, int]:
    now = datetime.now(UTC)
    ttl = settings.access_token_ttl_seconds
    payload = {
        "iss": settings.jwt_issuer,
        "aud": audience,
        "sub": str(user_id),
        "sid": str(session_id),
        "role": role,
        "iat": now,
        "nbf": now,
        "exp": now + timedelta(seconds=ttl),
        "jti": secrets.token_hex(8),
        "typ": "access",
    }
    token = jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm=_ALGORITHM)
    return token, ttl


def decode_access_token(settings: Settings, token: str, audience: Audience) -> AccessClaims:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[_ALGORITHM],
            audience=audience,
            issuer=settings.jwt_issuer,
            options={"require": ["exp", "iat", "sub", "sid", "aud", "iss"]},
            leeway=5,
        )
    except jwt.ExpiredSignatureError as exc:
        raise unauthorized(ErrorCode.TOKEN_EXPIRED, "Access token expired") from exc
    except jwt.InvalidTokenError as exc:
        raise unauthorized(ErrorCode.INVALID_TOKEN, "Invalid access token") from exc
    if payload.get("typ") != "access":
        raise unauthorized(ErrorCode.INVALID_TOKEN, "Invalid access token")
    try:
        return AccessClaims(
            user_id=uuid.UUID(payload["sub"]),
            session_id=uuid.UUID(payload["sid"]),
            role=str(payload.get("role", "user")),
            audience=audience,
        )
    except (ValueError, KeyError) as exc:
        raise unauthorized(ErrorCode.INVALID_TOKEN, "Invalid access token") from exc


def new_opaque_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """SHA-256 is appropriate for 256-bit random tokens (no brute-force risk, unlike passwords)."""
    return hashlib.sha256(token.encode()).hexdigest()


def pseudonymize(settings: Settings, value: str | None) -> str | None:
    """Keyed hash for IPs etc. so we can correlate abuse without storing raw identifiers."""
    if not value:
        return None
    key = settings.pseudonymization_key.get_secret_value().encode()
    return hmac.new(key, value.encode(), hashlib.sha256).hexdigest()
