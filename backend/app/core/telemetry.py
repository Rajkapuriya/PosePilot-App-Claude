"""OpenTelemetry tracing (opt-in).

Enabled only when `PP_OTEL_ENABLED=true` and an OTLP/HTTP endpoint is configured, so local
development and tests never export anything. Privacy: no request/response headers or bodies
are captured; SQL spans carry parameterised statements only (bound values are not recorded).
Logs get `trace_id`/`span_id` for correlation.
"""

from collections.abc import MutableMapping
from typing import Any

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import Settings

_provider: TracerProvider | None = None
EXCLUDED_URLS = "health/live,health/ready"


def setup_tracing(settings: Settings) -> TracerProvider | None:
    """Create the global tracer provider once per process (idempotent)."""
    global _provider
    if _provider is not None:
        return _provider
    if not settings.otel_enabled or not settings.otel_exporter_otlp_endpoint:
        return None
    provider = TracerProvider(
        resource=Resource.create(
            {"service.name": settings.otel_service_name, "deployment.environment": settings.env}
        )
    )
    provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=settings.otel_exporter_otlp_endpoint))
    )
    trace.set_tracer_provider(provider)
    _provider = provider
    return provider


def instrument_fastapi(app: Any, settings: Settings) -> None:
    provider = setup_tracing(settings)
    if provider is None:
        return
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

    FastAPIInstrumentor.instrument_app(app, tracer_provider=provider, excluded_urls=EXCLUDED_URLS)


def instrument_engine(engine: AsyncEngine, settings: Settings) -> None:
    provider = setup_tracing(settings)
    if provider is None:
        return
    from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor

    SQLAlchemyInstrumentor().instrument(engine=engine.sync_engine, tracer_provider=provider)


def instrument_celery(settings: Settings) -> None:
    provider = setup_tracing(settings)
    if provider is None:
        return
    from opentelemetry.instrumentation.celery import CeleryInstrumentor

    CeleryInstrumentor().instrument(tracer_provider=provider)  # type: ignore[no-untyped-call]


def trace_context_processor(
    _logger: Any, _method: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    ctx = trace.get_current_span().get_span_context()
    if ctx.is_valid:
        event_dict["trace_id"] = format(ctx.trace_id, "032x")
        event_dict["span_id"] = format(ctx.span_id, "016x")
    return event_dict
