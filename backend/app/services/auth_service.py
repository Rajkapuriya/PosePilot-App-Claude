"""Authentication use-cases: registration, login, rotation, social sign-in, recovery."""

import asyncio
import uuid
from datetime import timedelta

import structlog
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.container import Container
from app.core.errors import AppError, ErrorCode, forbidden, not_found, unauthorized
from app.core.ids import utcnow, uuid7
from app.models.user import (
    AuthIdentity,
    AuthProvider,
    OneTimeToken,
    OneTimeTokenPurpose,
    RefreshToken,
    User,
    UserSession,
    UserStatus,
)
from app.providers.email import EmailMessage
from app.repositories.users import SessionRepository, UserRepository, normalize_email
from app.schemas.auth import (
    DeviceInfo,
    GuestIn,
    GuestUpgradeIn,
    LoginIn,
    RegisterIn,
    ResetPasswordIn,
    SessionOut,
    SocialIn,
    TokenPair,
)
from app.schemas.user import UserOut
from app.security.passwords import hash_password, verify_password
from app.security.tokens import create_access_token, hash_token, new_opaque_token
from app.services.audit import RequestMeta, record_audit

log = structlog.get_logger(__name__)


def _email_taken() -> AppError:
    return AppError(ErrorCode.EMAIL_TAKEN, 409, "An account with this email already exists")


def _session_revoked() -> AppError:
    return unauthorized(ErrorCode.SESSION_REVOKED, "Session is no longer valid; sign in again")


def ensure_user_can_sign_in(user: User) -> None:
    if user.status is UserStatus.LOCKED:
        raise forbidden(ErrorCode.ACCOUNT_LOCKED, "This account is locked. Contact support.")
    if user.status is UserStatus.PENDING_DELETION:
        raise forbidden(
            ErrorCode.ACCOUNT_PENDING_DELETION, "This account is scheduled for deletion."
        )
    if user.status is not UserStatus.ACTIVE:
        raise unauthorized(ErrorCode.INVALID_CREDENTIALS)


class AuthService:
    def __init__(self, db: AsyncSession, container: Container, meta: RequestMeta) -> None:
        self.db = db
        self.c = container
        self.s = container.settings
        self.meta = meta
        self.users = UserRepository(db)
        self.sessions = SessionRepository(db)

    # ---------- helpers ----------
    async def _limit_ip(self, scope: str) -> None:
        await self.c.rate_limiter.hit(
            f"ip:{scope}",
            self.meta.ip_hash or "unknown",
            limit=self.s.rl_auth_per_ip_per_min,
            window_seconds=60,
        )

    async def _issue_tokens(
        self, user: User, device: DeviceInfo | None, *, is_new: bool = False
    ) -> TokenPair:
        session = UserSession(
            id=uuid7(),
            user_id=user.id,
            device_name=device.device_name if device else None,
            platform=device.platform if device else None,
            user_agent=(self.meta.user_agent or "")[:256] or None,
            ip_hash=self.meta.ip_hash,
            expires_at=utcnow() + timedelta(days=self.s.refresh_token_ttl_days),
        )
        self.db.add(session)
        await self.db.flush()  # no ORM relationship => ensure parent row is inserted first
        raw_refresh = new_opaque_token()
        self.db.add(RefreshToken(session_id=session.id, token_hash=hash_token(raw_refresh)))
        access, ttl = create_access_token(
            self.s, user_id=user.id, session_id=session.id, role=str(user.role)
        )
        return TokenPair(
            access_token=access,
            refresh_token=raw_refresh,
            expires_in=ttl,
            user=UserOut.from_user(user),
            is_new_user=is_new,
        )

    async def _create_one_time_token(
        self, user: User, purpose: OneTimeTokenPurpose, ttl_minutes: int
    ) -> str:
        # Invalidate earlier outstanding tokens of the same purpose.
        await self.db.execute(
            update(OneTimeToken)
            .where(
                OneTimeToken.user_id == user.id,
                OneTimeToken.purpose == purpose,
                OneTimeToken.used_at.is_(None),
            )
            .values(used_at=utcnow())
        )
        raw = new_opaque_token()
        self.db.add(
            OneTimeToken(
                user_id=user.id,
                purpose=purpose,
                token_hash=hash_token(raw),
                expires_at=utcnow() + timedelta(minutes=ttl_minutes),
            )
        )
        return raw

    async def _consume_one_time_token(self, raw: str, purpose: OneTimeTokenPurpose) -> User:
        result = await self.db.execute(
            select(OneTimeToken)
            .where(OneTimeToken.token_hash == hash_token(raw), OneTimeToken.purpose == purpose)
            .with_for_update()
        )
        ott = result.scalar_one_or_none()
        if ott is None or ott.used_at is not None or ott.expires_at <= utcnow():
            raise AppError(ErrorCode.INVALID_TOKEN, 400, "This link is invalid or has expired")
        ott.used_at = utcnow()
        user = await self.users.get(ott.user_id)
        if user is None:
            raise AppError(ErrorCode.INVALID_TOKEN, 400, "This link is invalid or has expired")
        return user

    async def _send_email(self, message: EmailMessage) -> None:
        try:
            await self.c.email.send(message)
        except Exception:  # email failure must not break the auth flow
            log.exception("email_send_failed", template=message.template)

    async def _send_verification(self, user: User) -> None:
        if not user.email or user.email_verified_at:
            return
        token = await self._create_one_time_token(
            user, OneTimeTokenPurpose.VERIFY_EMAIL, self.s.email_token_ttl_minutes
        )
        link = f"{self.s.app_link_base_url}verify-email?token={token}"
        await self._send_email(
            EmailMessage(
                to=user.email,
                subject=f"Verify your {self.s.app_name} email",
                body_text=f"Confirm your email address by opening this link:\n{link}\n\n"
                "If you did not create an account, you can ignore this message.",
                template="verify_email",
            )
        )

    # ---------- use-cases ----------
    async def register(self, data: RegisterIn) -> TokenPair:
        await self._limit_ip("register")
        email = normalize_email(str(data.email))
        if await self.users.get_by_email(email):
            raise _email_taken()
        password_hash = await asyncio.to_thread(hash_password, data.password)
        user = self.users.add(
            User(
                id=uuid7(),
                email=email,
                password_hash=password_hash,
                age_attested_at=utcnow(),
                locale=data.locale,
                last_login_at=utcnow(),
            )
        )
        try:
            await self.db.flush()
        except IntegrityError as exc:
            await self.db.rollback()
            raise _email_taken() from exc
        tokens = await self._issue_tokens(user, data.device, is_new=True)
        record_audit(self.db, "auth.register", actor_id=user.id, meta=self.meta)
        await self._send_verification(user)
        await self.db.commit()
        return tokens

    async def login(self, data: LoginIn) -> TokenPair:
        await self._limit_ip("login")
        email = normalize_email(str(data.email))
        await self.c.rate_limiter.hit(
            "login:account",
            hash_token(email),
            limit=self.s.rl_login_per_account_per_15min,
            window_seconds=900,
        )
        user = await self.users.get_by_email(email)
        ok, needs_rehash = await asyncio.to_thread(
            verify_password, user.password_hash if user else None, data.password
        )
        if user is None or not ok:
            raise unauthorized(ErrorCode.INVALID_CREDENTIALS, "Email or password is incorrect")
        ensure_user_can_sign_in(user)
        if needs_rehash:
            user.password_hash = await asyncio.to_thread(hash_password, data.password)
        user.last_login_at = utcnow()
        tokens = await self._issue_tokens(user, data.device)
        record_audit(self.db, "auth.login", actor_id=user.id, meta=self.meta)
        await self.db.commit()
        return tokens

    async def refresh(self, raw_refresh: str) -> TokenPair:
        await self._limit_ip("refresh")
        token = await self.sessions.get_refresh_token(hash_token(raw_refresh))
        if token is None:
            raise unauthorized(ErrorCode.INVALID_TOKEN, "Refresh token is invalid")
        session = await self.sessions.get(token.session_id)
        if session is None:
            raise _session_revoked()
        if token.rotated_at is not None:
            # Reuse of a rotated token => likely theft. Kill the whole session.
            await self.sessions.revoke(session, "refresh_reuse")
            record_audit(
                self.db,
                "auth.refresh_reuse_detected",
                actor_id=session.user_id,
                target_type="session",
                target_id=session.id,
                meta=self.meta,
            )
            await self.db.commit()
            raise _session_revoked()
        if session.revoked_at is not None or session.expires_at <= utcnow():
            raise _session_revoked()
        user = await self.users.get(session.user_id)
        if user is None:
            raise _session_revoked()
        ensure_user_can_sign_in(user)

        now = utcnow()
        token.rotated_at = now
        session.last_used_at = now
        session.expires_at = now + timedelta(days=self.s.refresh_token_ttl_days)
        new_raw = new_opaque_token()
        self.db.add(RefreshToken(session_id=session.id, token_hash=hash_token(new_raw)))
        access, ttl = create_access_token(
            self.s, user_id=user.id, session_id=session.id, role=str(user.role)
        )
        await self.db.commit()
        return TokenPair(
            access_token=access,
            refresh_token=new_raw,
            expires_in=ttl,
            user=UserOut.from_user(user),
        )

    async def logout(self, user: User, session_id: uuid.UUID) -> None:
        session = await self.sessions.get(session_id)
        if session and session.user_id == user.id:
            await self.sessions.revoke(session, "logout")
        record_audit(self.db, "auth.logout", actor_id=user.id, meta=self.meta)
        await self.db.commit()

    async def logout_all(self, user: User) -> int:
        count = await self.sessions.revoke_all(user.id, "logout_all")
        record_audit(
            self.db, "auth.logout_all", actor_id=user.id, meta=self.meta, details={"count": count}
        )
        await self.db.commit()
        return count

    async def create_guest(self, data: GuestIn) -> TokenPair:
        if not self.s.feature_flags.get("guest_mode", False):
            raise AppError(ErrorCode.FEATURE_DISABLED, 403, "Guest mode is not available")
        await self._limit_ip("guest")
        user = self.users.add(
            User(id=uuid7(), is_guest=True, age_attested_at=utcnow(), locale=data.locale)
        )
        await self.db.flush()
        tokens = await self._issue_tokens(user, data.device, is_new=True)
        record_audit(self.db, "auth.guest_created", actor_id=user.id, meta=self.meta)
        await self.db.commit()
        return tokens

    async def upgrade_guest(self, user: User, data: GuestUpgradeIn) -> UserOut:
        if not user.is_guest:
            raise AppError(ErrorCode.CONFLICT, 409, "Account is not a guest account")
        email = normalize_email(str(data.email))
        if await self.users.get_by_email(email):
            raise _email_taken()
        user.email = email
        user.password_hash = await asyncio.to_thread(hash_password, data.password)
        user.is_guest = False
        try:
            await self.db.flush()
        except IntegrityError as exc:
            await self.db.rollback()
            raise _email_taken() from exc
        record_audit(self.db, "auth.guest_upgraded", actor_id=user.id, meta=self.meta)
        await self._send_verification(user)
        await self.db.commit()
        return UserOut.from_user(user)

    async def social_sign_in(self, data: SocialIn) -> TokenPair:
        await self._limit_ip("social")
        provider = AuthProvider(data.provider)
        identity = await self.c.social.verify(provider, data.id_token, data.nonce)
        is_new = False
        user = await self.users.get_by_identity(provider, identity.subject)
        if user is None:
            existing = (
                await self.users.get_by_email(identity.email)
                if identity.email and identity.email_verified
                else None
            )
            if existing is not None:
                if existing.email_verified_at is None:
                    # The provider has proven ownership of this email; an unverified
                    # password account with the same email may have been squatted, so
                    # neutralise its password and sessions before linking.
                    existing.password_hash = None
                    existing.email_verified_at = utcnow()
                    await self.sessions.revoke_all(existing.id, "email_ownership_proven")
                user = existing
            else:
                is_new = True
                user = self.users.add(
                    User(
                        id=uuid7(),
                        email=identity.email if identity.email_verified else None,
                        email_verified_at=utcnow() if identity.email_verified else None,
                    )
                )
                await self.db.flush()
            self.db.add(
                AuthIdentity(
                    user_id=user.id,
                    provider=provider,
                    subject=identity.subject,
                    email=identity.email,
                )
            )
        ensure_user_can_sign_in(user)
        user.last_login_at = utcnow()
        try:
            await self.db.flush()
        except IntegrityError as exc:
            await self.db.rollback()
            raise AppError(ErrorCode.CONFLICT, 409, "Sign-in conflict, please retry") from exc
        tokens = await self._issue_tokens(user, data.device, is_new=is_new)
        record_audit(
            self.db,
            "auth.social_login",
            actor_id=user.id,
            meta=self.meta,
            details={"provider": provider.value, "new": is_new},
        )
        await self.db.commit()
        return tokens

    async def resend_verification(self, user: User) -> None:
        await self.c.rate_limiter.hit(
            "email:verify",
            str(user.id),
            limit=self.s.rl_email_send_per_account_per_hour,
            window_seconds=3600,
        )
        await self._send_verification(user)
        await self.db.commit()

    async def verify_email(self, raw: str) -> None:
        user = await self._consume_one_time_token(raw, OneTimeTokenPurpose.VERIFY_EMAIL)
        user.email_verified_at = user.email_verified_at or utcnow()
        record_audit(self.db, "auth.email_verified", actor_id=user.id, meta=self.meta)
        await self.db.commit()

    async def forgot_password(self, email_raw: str) -> None:
        """Always succeeds from the caller's perspective (no account enumeration)."""
        await self._limit_ip("forgot")
        email = normalize_email(email_raw)
        await self.c.rate_limiter.hit(
            "email:reset",
            hash_token(email),
            limit=self.s.rl_email_send_per_account_per_hour,
            window_seconds=3600,
        )
        user = await self.users.get_by_email(email)
        if user is None or user.status is not UserStatus.ACTIVE or not user.email:
            return
        token = await self._create_one_time_token(
            user, OneTimeTokenPurpose.RESET_PASSWORD, self.s.password_reset_ttl_minutes
        )
        link = f"{self.s.app_link_base_url}reset-password?token={token}"
        await self._send_email(
            EmailMessage(
                to=user.email,
                subject=f"Reset your {self.s.app_name} password",
                body_text=f"Reset your password using this link (valid for "
                f"{self.s.password_reset_ttl_minutes} minutes):\n{link}\n\n"
                "If you did not request this, you can ignore this message.",
                template="reset_password",
            )
        )
        record_audit(self.db, "auth.password_reset_requested", actor_id=user.id, meta=self.meta)
        await self.db.commit()

    async def reset_password(self, data: ResetPasswordIn) -> None:
        await self._limit_ip("reset")
        user = await self._consume_one_time_token(data.token, OneTimeTokenPurpose.RESET_PASSWORD)
        ensure_user_can_sign_in(user)
        user.password_hash = await asyncio.to_thread(hash_password, data.new_password)
        # Completing a reset via the emailed link also proves email ownership.
        user.email_verified_at = user.email_verified_at or utcnow()
        await self.sessions.revoke_all(user.id, "password_reset")
        record_audit(self.db, "auth.password_reset", actor_id=user.id, meta=self.meta)
        await self.db.commit()

    async def list_sessions(self, user: User, current: uuid.UUID) -> list[SessionOut]:
        return [
            SessionOut(
                id=s.id,
                device_name=s.device_name,
                platform=s.platform,
                created_at=s.created_at,
                last_used_at=s.last_used_at,
                current=s.id == current,
            )
            for s in await self.sessions.list_active(user.id)
        ]

    async def revoke_session(self, user: User, session_id: uuid.UUID) -> None:
        session = await self.sessions.get(session_id)
        if session is None or session.user_id != user.id:
            raise not_found("Session")
        await self.sessions.revoke(session, "user_revoked")
        record_audit(
            self.db,
            "auth.session_revoked",
            actor_id=user.id,
            target_type="session",
            target_id=session_id,
            meta=self.meta,
        )
        await self.db.commit()
