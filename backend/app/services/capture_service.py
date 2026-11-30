"""Real photos taken by the user, linked to the pose they tried, for side-by-side comparison."""

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode, not_found
from app.models.capture import CapturedPhoto
from app.models.media import MediaAsset, MediaKind, MediaStatus
from app.models.photoshoot import GeneratedPose, PoseStatus
from app.models.pose import PoseTemplate
from app.models.user import User
from app.providers.storage import ObjectStorage
from app.schemas.common import Page
from app.schemas.studio import CaptureAlignment, CaptureFeedbackIn, CaptureIn, CaptureOut
from app.services.common import ImageSigner, delete_media_assets, owned_media, page


class CaptureService:
    def __init__(self, db: AsyncSession, settings: Settings, storage: ObjectStorage) -> None:
        self.db = db
        self.s = settings
        self.storage = storage
        self.signer = ImageSigner(settings, storage)

    async def _owned(self, user: User, capture_id: uuid.UUID) -> CapturedPhoto:
        result = await self.db.execute(
            select(CapturedPhoto).where(
                CapturedPhoto.id == capture_id, CapturedPhoto.owner_id == user.id
            )
        )
        capture = result.scalar_one_or_none()
        if capture is None:
            raise not_found("Photo")
        return capture

    async def _out(self, capture: CapturedPhoto) -> CaptureOut:
        photo = self.signer.view(await self.db.get(MediaAsset, capture.media_id))
        if photo is None:
            raise not_found("Photo")
        compare, title, is_mock = None, None, False
        template_id = capture.template_id
        if capture.generated_pose_id:
            pose = await self.db.get(GeneratedPose, capture.generated_pose_id)
            if pose and pose.media_id:
                compare = self.signer.view(await self.db.get(MediaAsset, pose.media_id))
                is_mock = pose.provider == "mock"
                template_id = template_id or pose.template_id
        if template_id:
            template = await self.db.get(PoseTemplate, template_id)
            title = template.title if template else None
        return CaptureOut(
            id=capture.id,
            capture_mode=capture.capture_mode,
            photo=photo,
            generated_pose_id=capture.generated_pose_id,
            template_id=capture.template_id,
            compare_preview=compare,
            compare_is_mock=is_mock,
            compare_title=title,
            alignment=CaptureAlignment.model_validate(capture.alignment)
            if capture.alignment
            else None,
            user_rating=capture.user_rating,
            success=capture.success,
            created_at=capture.created_at,
        )

    async def create(self, user: User, data: CaptureIn) -> CaptureOut:
        media = await owned_media(self.db, user, data.media_id, MediaKind.CAPTURE)
        existing = await self.db.scalar(
            select(CapturedPhoto).where(CapturedPhoto.media_id == media.id)
        )
        if existing is not None:  # naturally idempotent on the uploaded media
            if existing.owner_id != user.id:
                raise not_found("Media")
            return await self._out(existing)
        if data.generated_pose_id:
            pose = await self.db.scalar(
                select(GeneratedPose).where(
                    GeneratedPose.id == data.generated_pose_id,
                    GeneratedPose.owner_id == user.id,
                    GeneratedPose.status == PoseStatus.DELIVERED,
                )
            )
            if pose is None:
                raise not_found("Pose")
        if data.template_id:
            template = await self.db.get(PoseTemplate, data.template_id)
            if template is None or not template.active:
                raise not_found("Pose")
        capture = CapturedPhoto(
            owner_id=user.id,
            media_id=media.id,
            generated_pose_id=data.generated_pose_id,
            template_id=data.template_id,
            capture_mode=data.capture_mode,
            alignment=data.alignment.model_dump() if data.alignment else {},
        )
        self.db.add(capture)
        try:
            await self.db.commit()
        except IntegrityError as exc:
            await self.db.rollback()
            raise AppError(ErrorCode.CONFLICT, 409, "This photo was already saved") from exc
        return await self._out(capture)

    async def list_for(self, user: User, cursor: str | None, limit: int) -> Page[CaptureOut]:
        stmt = (
            select(CapturedPhoto)
            .join(MediaAsset, MediaAsset.id == CapturedPhoto.media_id)
            .where(CapturedPhoto.owner_id == user.id, MediaAsset.status != MediaStatus.DELETED)
        )
        rows, next_cursor = await page(self.db, stmt, CapturedPhoto.id, cursor, limit)
        return Page[CaptureOut](items=[await self._out(c) for c in rows], next_cursor=next_cursor)

    async def get(self, user: User, capture_id: uuid.UUID) -> CaptureOut:
        return await self._out(await self._owned(user, capture_id))

    async def feedback(
        self, user: User, capture_id: uuid.UUID, data: CaptureFeedbackIn
    ) -> CaptureOut:
        capture = await self._owned(user, capture_id)
        if data.rating is not None:
            capture.user_rating = data.rating
        if data.success is not None:
            capture.success = data.success
        await self.db.commit()
        return await self._out(capture)

    async def delete(self, user: User, capture_id: uuid.UUID) -> None:
        capture = await self._owned(user, capture_id)
        media = await self.db.get(MediaAsset, capture.media_id)
        if media:
            await delete_media_assets(self.db, self.storage, [media])
        await self.db.delete(capture)
        await self.db.commit()
