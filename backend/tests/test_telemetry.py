from opentelemetry.sdk.trace import TracerProvider

from app.core.config import Settings
from app.core.telemetry import setup_tracing, trace_context_processor


def test_tracing_is_off_without_endpoint() -> None:
    assert setup_tracing(Settings(env="test", otel_enabled=True)) is None
    assert setup_tracing(Settings(env="test", otel_exporter_otlp_endpoint="http://x")) is None


def test_log_records_get_trace_ids_inside_a_span() -> None:
    tracer = TracerProvider().get_tracer("test")
    assert "trace_id" not in trace_context_processor(None, "info", {"event": "x"})
    with tracer.start_as_current_span("unit"):
        event = trace_context_processor(None, "info", {"event": "x"})
    assert len(event["trace_id"]) == 32 and len(event["span_id"]) == 16
