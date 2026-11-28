"""Secure media lifecycle: presigned upload -> confirm -> async validation -> signed access."""

import asyncio
import hashlib
import uuid

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode, not_found
from app.core.ids import utcnow, uuid7
from app.models.media import CLIENT_UPLOADABLE_KINDS, MediaAsset, MediaKind, MediaStatus
from app.models.user import User
from app.providers.moderation import ModerationService
from app.providers.storage import ObjectStorage
from app.providers.tasks import TaskQueue
from app.schemas.media import MediaOut, UploadUrlIn, UploadUrlOut
from app.security.rate_limit import RateLimiter
from app.utils.images import ImageRejectedError, sanitize_image

log = structlog.get_logger(__name__)

VALIDATE_TASK = "media.validate"


def storage_key(owner_id: uuid.UUID, kind: MediaKind, media_id: uuid.UUID) -> str:
    return f"users/{owner_id}/{kind.value}/{media_id}"


class MediaService:
    def __init__(
        self,
        db: AsyncSession,
        settings: Settings,
        storage: ObjectStorage,
        tasks: TaskQueue | None = None,
        rate_limiter: RateLimiter | None = None,
    ) -> None:
        self.db = db
        self.s = settings
        self.storage = storage
        self.tasks = tasks
        self.rl = rate_limiter

    async def _owned(self, user: User, media_id: uuid.UUID) -> MediaAsset:
        result = await self.db.execute(
            select(MediaAsset).where(
                MediaAsset.id == media_id,
                MediaAsset.owner_id == user.id,
                MediaAsset.status != MediaStatus.DELETED,
            )
        )
        asset = result.scalar_one_or_none()
        if asset is None:
            raise not_found("Media")
        return asset

    async def create_upload(self, user: User, data: UploadUrlIn) -> UploadUrlOut:
        kind = MediaKind(data.kind)
        if kind not in CLIENT_UPLOADABLE_KINDS:
            raise AppError(ErrorCode.FORBIDDEN, 403, "This media kind cannot be uploaded")
        if data.byte_size > self.s.max_upload_bytes:
            raise AppError(
                ErrorCode.MEDIA_TOO_LARGE,
                413,
                "File is too large",
                f"Maximum size is {self.s.max_upload_bytes // (1024 * 1024)} MB",
            )
        if self.rl:
            await self.rl.hit(
                "upload",
                str(user.id),
                limit=self.s.rl_uploads_per_user_per_hour,
                window_seconds=3600,
            )
        media_id = uuid7()
        key = storage_key(user.id, kind, media_id)
        self.db.add(
            MediaAsset(
                id=media_id,
                owner_id=user.id,
                kind=kind,
                storage_key=key,
                declared_content_type=data.content_type,
            )
        )
        presigned = self.storage.presign_upload(
            key,
            content_type=data.content_type,
            max_bytes=self.s.max_upload_bytes,
            expires_in=self.s.presign_upload_ttl_seconds,
        )
        await self.db.commit()
        return UploadUrlOut(
            media_id=media_id,
            upload_url=presigned.url,
            fields=presigned.fields,
            expires_in=presigned.expires_in,
            max_bytes=self.s.max_upload_bytes,
        )

    async def confirm_upload(self, user: User, media_id: uuid.UUID) -> MediaOut:
        asset = await self._owned(user, media_id)
        if asset.status is not MediaStatus.PENDING_UPLOAD:
            if asset.status in (MediaStatus.PROCESSING, MediaStatus.READY):
                return MediaOut.from_asset(asset)  # idempotent
            raise AppError(ErrorCode.MEDIA_INVALID_STATE, 409, "Media cannot be confirmed")
        info = await self.storage.head(asset.storage_key)
        if info is None:
            raise AppError(ErrorCode.MEDIA_NOT_UPLOADED, 409, "Upload not found; upload first")
        if info.size > self.s.max_upload_bytes:
            await self.storage.delete(asset.storage_key)
            asset.status = MediaStatus.REJECTED
            asset.rejection_code = "too_large"
            await self.db.commit()
            raise AppError(ErrorCode.MEDIA_TOO_LARGE, 413, "File is too large")
        asset.status = MediaStatus.PROCESSING
        asset.byte_size = info.size
        await self.db.commit()
        if self.tasks:
            self.tasks.enqueue(VALIDATE_TASK, media_id=str(asset.id))
        return MediaOut.from_asset(asset)

    async def get(self, user: User, media_id: uuid.UUID) -> MediaOut:
        asset = await self._owned(user, media_id)
        if asset.status is MediaStatus.READY:
            ttl = self.s.presign_download_ttl_seconds
            url = self.storage.presign_download(asset.storage_key, expires_in=ttl)
            return MediaOut.from_asset(asset, url, ttl)
        return MediaOut.from_asset(asset)

    async def delete(self, user: User, media_id: uuid.UUID) -> None:
        asset = await self._owned(user, media_id)
        await self.storage.delete(asset.storage_key)
        asset.status = MediaStatus.DELETED
        asset.deleted_at = utcnow()
        await self.db.commit()


async def _reject(
    db: AsyncSession, storage: ObjectStorage, asset: MediaAsset, code: str
) -> MediaStatus:
    """Rejected uploads are deleted from storage immediately; only metadata is kept."""
    await storage.delete(asset.storage_key)
    asset.status = MediaStatus.REJECTED
    asset.rejection_code = code
    asset.processed_at = utcnow()
    await db.commit()
    log.info("media_rejected", media_id=str(asset.id), code=code)
    return MediaStatus.REJECTED


async def process_uploaded_media(
    db: AsyncSession,
    settings: Settings,
    storage: ObjectStorage,
    moderation: ModerationService,
    media_id: uuid.UUID,
) -> MediaStatus:
    """Worker step: validate, sanitise and moderate an uploaded image. Idempotent."""
    asset = await db.get(MediaAsset, media_id, with_for_update=True)
    if asset is None or asset.status is not MediaStatus.PROCESSING:
        return asset.status if asset else MediaStatus.DELETED

    async def reject(code: str) -> MediaStatus:
        return await _reject(db, storage, asset, code)

    raw = await storage.get_bytes(asset.storage_key)
    if len(raw) > settings.max_upload_bytes:
        return await reject("too_large")
    try:
        image = await asyncio.to_thread(
            sanitize_image,
            raw,
            max_pixels=settings.max_image_pixels,
            max_dimension=settings.max_stored_dimension,
            min_short_side=settings.min_image_short_side,
        )
    except ImageRejectedError as exc:
        return await reject(exc.code)

    verdict = await moderation.moderate_image(image.data, image.content_type)
    asset.moderation = {
        "provider": verdict.provider,
        "allowed": verdict.allowed,
        "categories": verdict.flagged_categories,
        "needs_human_review": verdict.needs_human_review,
    }
    if not verdict.allowed:
        return await reject("policy")

    # Overwrite the original with the sanitised (metadata-free) version.
    await storage.put_bytes(asset.storage_key, image.data, content_type=image.content_type)
    asset.content_type = image.content_type
    asset.byte_size = len(image.data)
    asset.width = image.width
    asset.height = image.height
    asset.sha256 = hashlib.sha256(image.data).hexdigest()
    asset.quality = {**image.quality, "source_type": image.source_type}
    asset.status = MediaStatus.READY
    asset.processed_at = utcnow()
    await db.commit()
    return MediaStatus.READY
