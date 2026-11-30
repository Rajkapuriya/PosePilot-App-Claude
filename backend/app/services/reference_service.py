"""Reference profiles: the user's own photos (or an authorising adult's) used for previews."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode, not_found
from app.core.ids import utcnow
from app.models.media import MediaAsset, MediaKind, MediaStatus
from app.models.reference import (
    MAX_IMAGES_PER_PROFILE,
    ReferenceImage,
    ReferenceProfile,
    ReferenceRelationship,
)
from app.models.user import User
from app.providers.storage import ObjectStorage
from app.schemas.studio import (
    ReferenceImageIn,
    ReferenceImageOut,
    ReferenceProfileIn,
    ReferenceProfileOut,
    ReferenceProfilePatch,
)
from app.services.common import ImageSigner, delete_media_assets, owned_media

MAX_PROFILES_PER_USER = 10


class ReferenceService:
    def __init__(self, db: AsyncSession, settings: Settings, storage: ObjectStorage) -> None:
        self.db = db
        self.s = settings
        self.storage = storage
        self.signer = ImageSigner(settings, storage)

    async def _owned(self, user: User, profile_id: uuid.UUID) -> ReferenceProfile:
        result = await self.db.execute(
            select(ReferenceProfile).where(
                ReferenceProfile.id == profile_id, ReferenceProfile.owner_id == user.id
            )
        )
        profile = result.scalar_one_or_none()
        if profile is None:
            raise not_found("Reference profile")
        return profile

    async def _images(
        self, profile_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, list[tuple[ReferenceImage, MediaAsset]]]:
        out: dict[uuid.UUID, list[tuple[ReferenceImage, MediaAsset]]] = {p: [] for p in profile_ids}
        if not profile_ids:
            return out
        rows = await self.db.execute(
            select(ReferenceImage, MediaAsset)
            .join(MediaAsset, MediaAsset.id == ReferenceImage.media_id)
            .where(
                ReferenceImage.profile_id.in_(profile_ids),
                MediaAsset.status != MediaStatus.DELETED,
            )
            .order_by(ReferenceImage.created_at)
        )
        for image, media in rows.all():
            out[image.profile_id].append((image, media))
        return out

    def _out(
        self, profile: ReferenceProfile, images: list[tuple[ReferenceImage, MediaAsset]]
    ) -> ReferenceProfileOut:
        views = []
        for image, media in images:
            signed = self.signer.view(media)
            if signed is not None:
                views.append(ReferenceImageOut(id=image.id, role=image.role, image=signed))
        return ReferenceProfileOut(
            id=profile.id,
            label=profile.label,
            relationship=profile.relationship,
            images=views,
            ready_image_count=sum(1 for _, m in images if m.status is MediaStatus.READY),
            max_images=MAX_IMAGES_PER_PROFILE,
            created_at=profile.created_at,
        )

    async def list_for(self, user: User) -> list[ReferenceProfileOut]:
        rows = await self.db.execute(
            select(ReferenceProfile)
            .where(ReferenceProfile.owner_id == user.id)
            .order_by(ReferenceProfile.created_at)
        )
        profiles = list(rows.scalars())
        images = await self._images([p.id for p in profiles])
        return [self._out(p, images[p.id]) for p in profiles]

    async def get(self, user: User, profile_id: uuid.UUID) -> ReferenceProfileOut:
        profile = await self._owned(user, profile_id)
        images = await self._images([profile.id])
        return self._out(profile, images[profile.id])

    async def create(self, user: User, data: ReferenceProfileIn) -> ReferenceProfileOut:
        if not data.confirm_authorized:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                422,
                "Please confirm you are allowed to use these photos",
            )
        if data.relationship is ReferenceRelationship.AUTHORIZED_OTHER and not (
            self.s.feature_flags.get("references.authorized_others", False)
        ):
            raise AppError(
                ErrorCode.FEATURE_DISABLED, 403, "Profiles for other people are not available yet"
            )
        count = await self.db.scalar(
            select(func.count()).where(ReferenceProfile.owner_id == user.id)
        )
        if (count or 0) >= MAX_PROFILES_PER_USER:
            raise AppError(ErrorCode.REFERENCE_LIMIT, 409, "Profile limit reached")
        profile = ReferenceProfile(
            owner_id=user.id,
            label=data.label,
            relationship=data.relationship,
            authorization_attested_at=utcnow(),
        )
        self.db.add(profile)
        await self.db.commit()
        return self._out(profile, [])

    async def rename(
        self, user: User, profile_id: uuid.UUID, data: ReferenceProfilePatch
    ) -> ReferenceProfileOut:
        profile = await self._owned(user, profile_id)
        profile.label = data.label
        await self.db.commit()
        return await self.get(user, profile_id)

    async def delete(self, user: User, profile_id: uuid.UUID) -> None:
        """Deletes the profile and erases its photos from storage."""
        profile = await self._owned(user, profile_id)
        images = await self._images([profile.id])
        await delete_media_assets(self.db, self.storage, [m for _, m in images[profile.id]])
        await self.db.delete(profile)
        await self.db.commit()

    async def add_image(
        self, user: User, profile_id: uuid.UUID, data: ReferenceImageIn
    ) -> ReferenceProfileOut:
        profile = await self._owned(user, profile_id)
        await owned_media(self.db, user, data.media_id, MediaKind.REFERENCE)
        # Serialise concurrent adds to the same profile so the limit can't be exceeded.
        await self.db.execute(
            select(ReferenceProfile.id).where(ReferenceProfile.id == profile.id).with_for_update()
        )
        existing = await self.db.scalar(
            select(ReferenceImage.id).where(ReferenceImage.media_id == data.media_id)
        )
        if existing is not None:
            raise AppError(ErrorCode.CONFLICT, 409, "This photo is already in a profile")
        images = await self._images([profile.id])
        if len(images[profile.id]) >= MAX_IMAGES_PER_PROFILE:
            raise AppError(
                ErrorCode.REFERENCE_LIMIT,
                409,
                f"A profile can hold up to {MAX_IMAGES_PER_PROFILE} photos",
            )
        self.db.add(ReferenceImage(profile_id=profile.id, media_id=data.media_id, role=data.role))
        await self.db.commit()
        return await self.get(user, profile_id)

    async def remove_image(self, user: User, profile_id: uuid.UUID, image_id: uuid.UUID) -> None:
        profile = await self._owned(user, profile_id)
        row = await self.db.execute(
            select(ReferenceImage, MediaAsset)
            .join(MediaAsset, MediaAsset.id == ReferenceImage.media_id)
            .where(ReferenceImage.id == image_id, ReferenceImage.profile_id == profile.id)
        )
        found = row.one_or_none()
        if found is None:
            raise not_found("Photo")
        image, media = found
        await delete_media_assets(self.db, self.storage, [media])
        await self.db.delete(image)
        await self.db.commit()

    async def ready_images_for(
        self, user_id: uuid.UUID, profile_ids: list[uuid.UUID]
    ) -> list[MediaAsset]:
        rows = await self.db.execute(
            select(MediaAsset)
            .join(ReferenceImage, ReferenceImage.media_id == MediaAsset.id)
            .join(ReferenceProfile, ReferenceProfile.id == ReferenceImage.profile_id)
            .where(
                ReferenceProfile.id.in_(profile_ids),
                ReferenceProfile.owner_id == user_id,
                MediaAsset.status == MediaStatus.READY,
            )
            .order_by(ReferenceImage.created_at)
        )
        return list(rows.scalars())
