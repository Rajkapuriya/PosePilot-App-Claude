# ADR-012: Resumable per-pose generation with credit settlement per pose
**Status:** Accepted · 2026-11-29

**Context:** Preview generation calls slow, failure-prone external providers. Users must never pay for previews they don't receive, double-taps and retries must not double-charge, and a crashed worker must not strand reserved credits.

**Decision:**
- `POST /photoshoots/{id}/generate` requires an `Idempotency-Key` (unique per user). It runs a **deterministic, explainable pose planner** (hard filters for participants, difficulty, posture and accessibility; safety exclusions from scene hazards; scoring by environment and style). It then creates one `generated_poses` row per planned pose and reserves credits, all in **one transaction** serialised per user by a row lock on `credit_balances`. Only one active job per user.
- The worker re-checks consent, account state and inputs at run time, then renders poses one by one. Each pose is **delivered and settled in one transaction** (media row + instructions + ledger `settle` + counters). Failed, cancelled or unrendered poses are **released**. Ledger idempotency keys (`settle:{pose}`, `release:{pose}`) make every step repeatable.
- Workers heartbeat. A beat task re-queues jobs with stale heartbeats; claiming skips jobs with a fresh heartbeat, completed poses are skipped, and `run_attempts` is bounded.
- Provider output is re-encoded (validates the image and strips metadata), moderated, and judged; there is at most `generation_max_attempts_per_pose` attempts per pose. Instructions are validated against a strict schema; if the writer fails, the job falls back to a deterministic composer instead of failing.
- Kill switch (`generation.enabled`) and a daily AI budget cap are checked before reserving.

**Consequences:** Partial success is normal and billed exactly. The planner can later gain an LLM re-ranker, but safety filtering stays deterministic. Fault-injection tests cover transient, permanent, policy and quality failures, cancellation (queued and running), consent withdrawal, idempotency and crash recovery.
