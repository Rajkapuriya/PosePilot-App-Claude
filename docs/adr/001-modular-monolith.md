# ADR-001: Modular monolith with separately scaled workers
**Status:** Accepted · 2026-11-28
**Context:** MVP team is small; domains (auth, media, generation, billing) are tightly related and share transactions (e.g. credit settlement with job status).
**Decision:** One FastAPI codebase organised by domain (`api → services → repositories/ports`), stateless API containers, and Celery workers on dedicated queues (`media`, `ai`, `notify`, `maintenance`) deployed and autoscaled independently.
**Consequences:** Simple deploys and local dev; transactional consistency without distributed sagas. Module boundaries must be respected (services never import API modules) so domains can be extracted later if load demands it.
