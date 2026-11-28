"""Server-side verification of Google / Apple ID tokens.

The mobile app obtains an ID token from the platform SDK and sends it here; we verify
signature (provider JWKS), issuer, audience, expiry and (when supplied) nonce.
For Apple the app must pass SHA-256(raw_nonce) to Apple and send raw_nonce to us.
"""

import asyncio
import hashlib
from dataclasses import dataclass
from typing import Any, Protocol

import jwt

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.models.user import AuthProvider

GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("accounts.google.com", "https://accounts.google.com")
APPLE_JWKS_URL = "https://appleid.apple.com/auth/keys"
APPLE_ISSUER = "https://appleid.apple.com"


@dataclass(frozen=True, slots=True)
class SocialIdentity:
    provider: AuthProvider
    subject: str
    email: str | None
    email_verified: bool


class SocialTokenVerifier(Protocol):
    async def verify(
        self, provider: AuthProvider, id_token: str, nonce: str | None
    ) -> SocialIdentity: ...


def _invalid(detail: str = "Social sign-in token could not be verified") -> AppError:
    return AppError(ErrorCode.SOCIAL_TOKEN_INVALID, 401, "Invalid social token", detail)


def _truthy(value: Any) -> bool:
    return value is True or (isinstance(value, str) and value.lower() == "true")


class JwksSocialTokenVerifier:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._google = jwt.PyJWKClient(GOOGLE_JWKS_URL, cache_keys=True, lifespan=3600)
        self._apple = jwt.PyJWKClient(APPLE_JWKS_URL, cache_keys=True, lifespan=3600)

    async def verify(
        self, provider: AuthProvider, id_token: str, nonce: str | None
    ) -> SocialIdentity:
        if provider is AuthProvider.GOOGLE:
            audiences, issuers, client = (
                self._settings.google_client_ids,
                list(GOOGLE_ISSUERS),
                self._google,
            )
        else:
            audiences, issuers, client = (
                self._settings.apple_audiences,
                [APPLE_ISSUER],
                self._apple,
            )
        if not audiences:
            raise AppError(
                ErrorCode.PROVIDER_NOT_CONFIGURED, 503, f"{provider.value} sign-in not configured"
            )
        try:
            signing_key = await asyncio.to_thread(client.get_signing_key_from_jwt, id_token)
            claims: dict[str, Any] = jwt.decode(
                id_token,
                signing_key.key,
                algorithms=["RS256"],
                audience=audiences,
                options={"require": ["exp", "iat", "iss", "aud", "sub"], "verify_iss": False},
                leeway=10,
            )
        except (jwt.PyJWKClientError, jwt.InvalidTokenError) as exc:
            raise _invalid() from exc
        return validate_claims(provider, claims, issuers, nonce)


def validate_claims(
    provider: AuthProvider, claims: dict[str, Any], issuers: list[str], nonce: str | None
) -> SocialIdentity:
    if claims.get("iss") not in issuers:
        raise _invalid("Unexpected token issuer")
    if provider is AuthProvider.APPLE:
        if not nonce:
            raise _invalid("Nonce is required for Apple sign-in")
        expected = hashlib.sha256(nonce.encode()).hexdigest()
        if claims.get("nonce") != expected:
            raise _invalid("Nonce mismatch")
    elif nonce is not None and claims.get("nonce") != nonce:
        raise _invalid("Nonce mismatch")
    email = claims.get("email")
    return SocialIdentity(
        provider=provider,
        subject=str(claims["sub"]),
        email=email.strip().lower() if isinstance(email, str) else None,
        email_verified=_truthy(claims.get("email_verified")),
    )
