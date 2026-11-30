# ADR-013: OpenTelemetry tracing is opt-in and privacy-preserving
**Status:** Accepted · 2026-11-29

**Decision:** Use the OTel SDK with OTLP/HTTP export, enabled only when `PP_OTEL_ENABLED` and an endpoint are set. Instrument FastAPI (health probes excluded), SQLAlchemy (parameterised statements only) and Celery. Do not capture request/response headers or bodies. Correlate logs with `trace_id`/`span_id` via a structlog processor.

**Consequences:** Zero overhead and no data egress in local and test runs. Choosing a backend (Grafana Tempo, Honeycomb, AWS X-Ray via the ADOT collector, …) is a deployment decision with cost implications, so it needs approval before staging.
