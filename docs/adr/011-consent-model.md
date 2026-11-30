# ADR-011: Purpose-level consent bound to versioned documents
**Status:** Accepted · 2026-11-28
**Decision:** Consent is recorded per purpose (terms, privacy, image processing, AI generation, analytics, marketing, research) in an append-only table; the latest row per purpose is the current state. Doc-backed purposes must reference the *current* legal document version; publishing a version with `requires_reconsent` invalidates prior acceptance. API dependencies (`get_member`, `require_consent(...)`) enforce consent server-side; the mobile gate mirrors it for UX only.
**Consequences:** Auditable evidence for DPDP/GDPR; withdrawal takes effect on the next request. Deleting consent rows requires the explicit purge flag used by account-deletion jobs.
