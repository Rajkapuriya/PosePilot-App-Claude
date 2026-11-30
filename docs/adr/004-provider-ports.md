# ADR-004: Provider-agnostic ports
**Status:** Accepted · 2026-11-28
**Decision:** Every external dependency is behind a Protocol in `app/providers/` (`ObjectStorage`, `EmailSender`, `TaskQueue`, `ModerationService`, `SocialTokenVerifier`; AI ports added in Phase 2). Adapters are wired only in `core/container.py`. `Settings` refuses mock AI/moderation providers in production and the in-memory email sender outside local/test.
**Consequences:** Tests inject doubles without patching; providers can be swapped by configuration. Mock providers can never silently reach production.
