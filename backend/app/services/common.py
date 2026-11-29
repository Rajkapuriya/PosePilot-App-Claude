"""Helpers shared by Phase 2 services: signed image views, ownership lookups, pagination."""

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode, not_found
from app.models.media import MediaAsset, MediaKind, MediaStatus
from app.models.user import User
from app.providers.storage import ObjectStorage
from app.schemas.studio import SignedImage

MAX_PAGE = 50


class ImageSigner:
    def __init__(self, settings: Settings, storage: ObjectStorage) -> None:
        self.s = settings
        self.storage = storage

    def view(self, asset: MediaAsset | None) -> SignedImage | None:
        if asset is None or asset.status is MediaStatus.DELETED:
            return None
        url, ttl = None, None
        if asset.status is MediaStatus.READY:
            ttl = self.s.presign_download_ttl_seconds
            url = self.storage.presign_download(asset.storage_key, expires_in=ttl)
        return SignedImage(
            media_id=asset.id,
            status=asset.status,
            url=url,
            expires_in=ttl,
            width=asset.width,
            height=asset.height,
            quality_hints=list((asset.quality or {}).get("hints", [])),
            rejection_code=asset.rejection_code,
        )


async def owned_media(
    db: AsyncSession, user: User, media_id: uuid.UUID, kind: MediaKind
) -> MediaAsset:
    """Media owned by `user` of the given kind that is processing or ready (else 404/409)."""
    result = await db.execute(
        select(MediaAsset).where(
            MediaAsset.id == media_id,
            MediaAsset.owner_id == user.id,
            MediaAsset.kind == kind,
            MediaAsset.status != MediaStatus.DELETED,
        )
    )
    asset = result.scalar_one_or_none()
    if asset is None:
        raise not_found("Media")
    if asset.status not in (MediaStatus.PROCESSING, MediaStatus.READY):
        raise AppError(
            ErrorCode.MEDIA_NOT_READY, 409, "This photo can't be used", asset.rejection_code
        )
    return asset


async def media_by_id(
    db: AsyncSession, ids: Sequence[uuid.UUID | None]
) -> dict[uuid.UUID, MediaAsset]:
    wanted = [i for i in ids if i is not None]
    if not wanted:
        return {}
    rows = await db.execute(select(MediaAsset).where(MediaAsset.id.in_(wanted)))
    return {m.id: m for m in rows.scalars()}


async def delete_media_assets(
    db: AsyncSession, storage: ObjectStorage, assets: Sequence[MediaAsset]
) -> None:
    from app.core.ids import utcnow

    for asset in assets:
        if asset.status is not MediaStatus.DELETED:
            await storage.delete(asset.storage_key)
            asset.status = MediaStatus.DELETED
            asset.deleted_at = utcnow()


def parse_cursor(cursor: str | None) -> uuid.UUID | None:
    if not cursor:
        return None
    try:
        return uuid.UUID(cursor)
    except ValueError as exc:
        raise AppError(ErrorCode.VALIDATION_ERROR, 422, "Invalid cursor") from exc


async def page[M](
    db: AsyncSession,
    stmt: Select[M],
    id_col: InstrumentedAttribute[uuid.UUID],
    cursor: str | None,
    limit: int,
) -> tuple[list[M], str | None]:
    """Keyset pagination on UUIDv7 ids (time-ordered), newest first."""
    limit = max(1, min(limit, MAX_PAGE))
    after = parse_cursor(cursor)
    if after is not None:
        stmt = stmt.where(id_col < after)
    rows = list((await db.execute(stmt.order_by(id_col.desc()).limit(limit + 1))).scalars())
    next_cursor = None
    if len(rows) > limit:
        rows = rows[:limit]
        last: Any = rows[-1]
        next_cursor = str(last.id)
    return rows, next_cursor
