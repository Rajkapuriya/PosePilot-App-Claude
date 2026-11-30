# ADR-007: RevenueCat for store billing
**Status:** Proposed · 2026-11-28 (decide in Phase 4)
**Decision:** Use RevenueCat to integrate StoreKit and Play Billing; the backend verifies purchases via RevenueCat's REST API and signed webhooks, and is the only authority for entitlements and credits.
**Consequences:** Faster, store-compliant billing; RevenueCat fees above a revenue threshold (verify current pricing before adoption).
