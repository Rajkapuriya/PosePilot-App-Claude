"""Composition root: builds concrete adapters from settings (dependency injection)."""

from dataclasses import dataclass

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.db import create_engine, create_sessionmaker
from app.core.telemetry import instrument_engine
from app.providers.ai.gemini import build_gemini_providers
from app.providers.ai.mock import build_mock_providers
from app.providers.ai.ports import AIProviders
from app.providers.email import EmailSender, InMemoryEmailSender, SmtpEmailSender
from app.providers.moderation import MockModerationService, ModerationService
from app.providers.storage import ObjectStorage, S3ObjectStorage
from app.providers.tasks import CeleryTaskQueue, TaskQueue
from app.security.rate_limit import RateLimiter
from app.security.social import JwksSocialTokenVerifier, SocialTokenVerifier


@dataclass
class Container:
    settings: Settings
    engine: AsyncEngine
    sessionmaker: async_sessionmaker[AsyncSession]
    redis: Redis
    rate_limiter: RateLimiter
    storage: ObjectStorage
    email: EmailSender
    tasks: TaskQueue
    social: SocialTokenVerifier
    moderation: ModerationService
    ai: AIProviders

    async def aclose(self) -> None:
        await self.redis.aclose()
        await self.engine.dispose()


def _build_moderation(settings: Settings) -> ModerationService:
    if settings.moderation_provider == "mock":
        return MockModerationService()
    raise NotImplementedError(
        f"Moderation provider '{settings.moderation_provider}' is not implemented yet (Phase 2)"
    )


def _build_ai(settings: Settings) -> AIProviders:
    if settings.ai_provider == "mock":
        return build_mock_providers()
    if settings.ai_provider == "gemini":
        return build_gemini_providers(settings)
    # Real adapters are added after API keys with spend caps are approved (Phase 0, doc 03).
    raise NotImplementedError(f"AI provider '{settings.ai_provider}' is not implemented yet")


def build_container(settings: Settings) -> Container:
    from app.workers.celery_app import celery_app

    engine = create_engine(settings)
    instrument_engine(engine, settings)
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    email: EmailSender = (
        InMemoryEmailSender() if settings.email_provider == "memory" else SmtpEmailSender(settings)
    )
    return Container(
        settings=settings,
        engine=engine,
        sessionmaker=create_sessionmaker(engine),
        redis=redis,
        rate_limiter=RateLimiter(redis),
        storage=S3ObjectStorage(settings),
        email=email,
        tasks=CeleryTaskQueue(celery_app),
        social=JwksSocialTokenVerifier(settings),
        moderation=_build_moderation(settings),
        ai=_build_ai(settings),
    )
