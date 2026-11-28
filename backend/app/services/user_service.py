import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ErrorCode
from app.core.ids import utcnow
from app.models.user import User, UserProfile, UserStatus
from app.repositories.users import SessionRepository
from app.schemas.user import DeleteAccountIn, UserOut, UserPatch
from app.security.passwords import verify_password
from app.services.audit import RequestMeta, record_audit


class UserService:
    def __init__(self, db: AsyncSession, meta: RequestMeta) -> None:
        self.db = db
        self.meta = meta

    async def update_me(self, user: User, patch: UserPatch) -> UserOut:
        data = patch.model_dump(exclude_unset=True)
        if user.profile is None:
            user.profile = UserProfile()
        profile = user.profile
        if "locale" in data and data["locale"] is not None:
            user.locale = data["locale"]
        if "display_name" in data:
            profile.display_name = data["display_name"]
        if data.get("preferred_styles") is not None:
            profile.preferred_styles = data["preferred_styles"]
        if data.get("accessibility") is not None:
            profile.accessibility = data["accessibility"]
        if data.get("notification_prefs") is not None:
            profile.notification_prefs = data["notification_prefs"]
        if data.get("personalization_enabled") is not None:
            profile.personalization_enabled = data["personalization_enabled"]
        if "retention_days" in data:
            profile.retention_days = data["retention_days"]
        await self.db.commit()
        return UserOut.from_user(user)

    async def attest_age(self, user: User) -> UserOut:
        if user.age_attested_at is None:
            user.age_attested_at = utcnow()
            record_audit(self.db, "user.age_attested", actor_id=user.id, meta=self.meta)
            await self.db.commit()
        return UserOut.from_user(user)

    async def request_deletion(self, user: User, data: DeleteAccountIn) -> None:
        """Locks the account immediately; the purge worker (Phase 5) erases data asynchronously.

        Store subscriptions cannot be cancelled server-side; the client must show
        store-specific cancellation guidance before calling this.
        """
        if user.password_hash:
            ok, _ = await asyncio.to_thread(
                verify_password, user.password_hash, data.password or ""
            )
            if not ok:
                raise AppError(
                    ErrorCode.INVALID_CREDENTIALS, 401, "Password is required to delete account"
                )
        user.status = UserStatus.PENDING_DELETION
        user.deletion_requested_at = utcnow()
        await SessionRepository(self.db).revoke_all(user.id, "account_deletion")
        record_audit(self.db, "user.deletion_requested", actor_id=user.id, meta=self.meta)
        await self.db.commit()
