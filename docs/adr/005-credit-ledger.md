# ADR-005: Append-only credit ledger
**Status:** Accepted · 2026-11-28 · Implemented 2026-11-29 (grants, reserve/settle/release, nightly reconciliation); purchases and expiry in Phase 4
**Decision:** `credit_ledger` rows are immutable (DB trigger, same mechanism as consent/audit tables); balances are a materialised row updated in the same transaction under `SELECT … FOR UPDATE`; every mutation carries a unique idempotency key. Generation reserves credits, then settles delivered poses and releases the rest.
**Consequences:** Duplicate deductions are impossible by constraint; nightly reconciliation verifies balance = sum(ledger).
