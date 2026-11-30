"""Unauthenticated endpoints: legal documents, remote app config, health."""

from typing import Any

from fastapi import APIRouter, Query
from sqlalchemy import text

from app.api.deps import ContainerDep, DbDep
from app.core.errors import not_found
from app.models.consent import LegalDocType
from app.schemas.consent import LegalDocumentOut
from app.services.consent_service import ConsentService

router = APIRouter(tags=["public"])

LocaleQuery = Query(default="en", max_length=16, pattern=r"^[a-zA-Z]{2,3}(-[a-zA-Z0-9]{2,8})?$")


@router.get("/legal/documents")
async def list_legal_documents(db: DbDep, locale: str = LocaleQuery) -> list[LegalDocumentOut]:
    docs = await ConsentService(db).current_documents(locale)
    return [LegalDocumentOut.model_validate(d) for d in docs]


@router.get("/legal/documents/{doc_type}")
async def get_legal_document(
    doc_type: LegalDocType, db: DbDep, locale: str = LocaleQuery
) -> LegalDocumentOut:
    doc = await ConsentService(db).current_document(doc_type, locale)
    if doc is None:
        raise not_found("Document")
    return LegalDocumentOut.model_validate(doc)


@router.get("/config/app")
async def app_config(c: ContainerDep) -> dict[str, Any]:
    s = c.settings
    return {
        "app_name": s.app_name,
        "min_supported_version": s.min_supported_app_version,
        "features": s.feature_flags,
        "limits": {
            "max_upload_bytes": s.max_upload_bytes,
            "min_image_short_side": s.min_image_short_side,
            "max_previews_per_photoshoot": s.generation_max_previews,
        },
        "credits_per_preview": s.credits_per_preview,
        # Lets the app label previews honestly as mock output in development builds.
        "ai_provider_is_mock": c.ai.is_mock,
        # True on the free Gemini tier: the app must explain what research consent allows.
        "scene_ai_trains_on_inputs": c.ai.scene_trains_on_inputs,
        "supported_locales": ["en", "hi", "gu"],
    }


health_router = APIRouter(tags=["health"])


@health_router.get("/health/live")
async def live() -> dict[str, str]:
    return {"status": "ok"}


@health_router.get("/health/ready")
async def ready(db: DbDep, c: ContainerDep) -> dict[str, str]:
    await db.execute(text("SELECT 1"))
    await c.redis.ping()
    return {"status": "ready"}
