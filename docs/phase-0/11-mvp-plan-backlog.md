# 11 — MVP Development Plan & Backlog

Estimates assume one AI coding agent + one human reviewer/tester with physical devices. Each milestone ends with lint + typecheck + tests + build actually executed and a milestone report (brief §26).

## Milestones
| Milestone | Scope | Exit criteria |
|---|---|---|
| **M1 Foundation** (Phase 1) | Monorepo (pnpm/turbo + uv), Expo app shell w/ Expo Router, tabs, design tokens + core components, i18n (EN/HI/GU scaffolding), FastAPI skeleton, config, errors, logging, OTel, Docker Compose (pg, redis, minio, mailpit), Alembic baseline, auth (email, refresh rotation, Google, Apple, guest), age attestation, consent mgmt + legal versions, presigned media upload + validation pipeline, CI (lint/type/test/secret scan) | Register→consent→upload a validated image end-to-end on Android emulator + iOS simulator; BOLA tests pass |
| **M2 Core AI MVP** (Phase 2) | Reference profiles, destinations, scene analysis, pose templates seed (≈40 original poses incl. seated), photoshoot config, generation job pipeline w/ Mock + 1 real provider (after approval), credit reserve/settle/refund (free grant only), progress, gallery, instructions, saved poses, basic capture upload + compare | 4-preview generation completes or refunds correctly under fault injection; schema-validated instructions |
| **M3 Intelligent camera** (Phase 3) | VisionCamera dev build, MoveNet frame processor, Skia skeleton/silhouette, matcher, guidance engine, TTS + haptics, timer, opt-in auto-capture, tripod & couple modes, offline pose pack, unsupported-device fallback | ≥10 Hz on reference mid-range Android; guidance correctness unit tests; physical device test log |
| **M4 Monetisation & personalisation** (Phase 4) | RevenueCat (sandbox), plans config, packs, subscription, trip pass, webhooks, entitlement service, ledger reconciliation, trips, collections, notifications (push+in-app), preferences | Sandbox purchases/restores verified on both stores; webhook replay tests |
| **M5 Admin & compliance** (Phase 5) | Admin SPA, RBAC+MFA, moderation queue, reports, support tickets, data export/deletion workers, audit logs, break-glass, feature flags/pricing UI, cost dashboard, analytics dashboard, legal drafts | Deletion propagates (S3, DB, RC, analytics) verified by integration test |
| **M6 Hardening** (Phase 6) | E2E (Maestro), security testing, perf budgets on devices, accessibility audit, AI eval bake-off report, Terraform staging, release configs, runbooks | Release-candidate checklist (brief §25) |

## Epics (abbreviated backlog)
- **E-AUTH** register/login/refresh/social/guest/verify/reset/sessions/logout-all — AC: refresh reuse revokes family; rate-limited; tokens never logged.
- **E-CONSENT** versioned docs, purpose-level consent, re-consent on material change, withdrawal disables dependent features within same request.
- **E-MEDIA** presign, confirm, validate (signature, size, pixels, EXIF strip, orientation, quality, moderation, minor check), signed GET, delete.
- **E-REF / E-DEST / E-SCENE** CRUD + quality feedback + analysis schema.
- **E-GEN** job orchestration, per-pose tasks, cancel, regenerate, idempotency, circuit breaker, DLQ, budgets, kill switch.
- **E-CREDIT** ledger, balances, reconciliation, expiry, admin adjust (dual approval).
- **E-POSE-LIB** templates, filters, search, offline pack, licence tracking.
- **E-CAM** camera modes, CV pipeline, guidance engine, feedback, accessibility.
- **E-CAPTURE** capture, compare, server feedback, user rating → success metric.
- **E-BILL** RevenueCat, plans, entitlements, webhooks, history, restore.
- **E-TRIP / E-COLL / E-NOTIF / E-SUPPORT / E-PRIVACY / E-ADMIN / E-I18N / E-A11Y / E-ANALYTICS / E-OPS**.
- **E-AI-EVAL** authorised evaluation dataset (consented volunteers / licensed stock with model releases), rubric, blind rating tool in admin, metrics: scene preservation, pose feasibility, likeness consistency (human-rated), artifact rate, latency, cost per accepted image, real-world reproduction rate. No attractiveness metric.

## Approval checklist
Please confirm or amend:
1. **Plan & stack** in docs 02/04 (Expo Router, RTK Query, MoveNet via fast-tflite, FastAPI + Celery, self-hosted auth, RevenueCat, Vite admin, AWS).
2. **Launch market order** — assumed India first, then UK/EU/US. Changes compliance priority.
3. **AI providers for Phase 2** — build Gemini + OpenAI adapters and run a bake-off; you will need to create API keys with hard spend caps (est. ≤ $50 for evaluation). Approve?
4. **Local environment** — install Python 3.12 (+ uv) and Docker Desktop (or approve the no-Docker fallback in doc 12).
5. **Scope trims for MVP** — "authorised other person" reference profiles behind a flag; live guidance supports solo + couple (groups later). OK?
6. Git: initialise a repository here with `main` + feature branches and Conventional Commits. OK?
