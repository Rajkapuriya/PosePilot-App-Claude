# Phase 1 — Foundation: Milestone Report

Date: 2026-11-28 · Branch: `feat/phase-1-foundation` · Status: **code-complete at unit/integration level; on-device verification outstanding**

## 1. Features implemented

**Backend (FastAPI, Python 3.12)**
- Modular-monolith skeleton: typed settings with production guards, DI container, RFC 9457 errors, structured JSON logging with secret redaction, request IDs, security headers, health/readiness probes.
- Authentication: email registration/login (Argon2id), 10-min access JWT bound to a server session, rotating refresh tokens with **reuse detection** (revokes the session), logout / logout-all / per-device revocation, guest accounts + upgrade, Google & Apple ID-token verification (JWKS, issuer, audience, nonce), email verification, password reset (revokes all sessions), rate limiting per IP and per account, account-squatting protection on social linking.
- Eligibility & privacy: 18+ attestation, purpose-level consent tied to versioned legal documents with re-consent on material changes, append-only consent and audit tables enforced by DB triggers, account-deletion request (locks account, revokes sessions).
- Secure media: presigned S3 POST (content-type, SSE and size bound in policy) → confirm → async Celery validation: magic-byte sniffing, decompression-bomb guard, EXIF orientation then **all metadata incl. GPS stripped**, re-encode, advisory quality hints (exposure/blur/resolution — never appearance), moderation port, short-lived signed downloads, object-level authorization (404 for others' media).
- Alembic migration, CLI (`seed-legal`, `export-openapi`), Dockerfile, docker-compose (Postgres, Redis, MinIO, Mailpit, API, worker).

**Mobile (Expo SDK 58, React Native 0.88, TypeScript 6 strict)**
- Navigation gates via `Stack.Protected`: signed-out → age check → consent → app tabs (Home, Explore, Camera, Collections, Profile; Camera visually prominent and labelled).
- Screens: welcome, onboarding (incl. AI limitations & privacy), login, register, guest, forgot/reset password, email verification (deep links), age gate, consent, home, profile (language switch, sign-out, sign-out-all), signed-in devices, privacy choices, account deletion (with store-subscription warning). Loading, error and offline states included; no non-functional buttons — not-yet-built features show honest empty states.
- RTK Query client on generated OpenAPI types; single-flight token refresh; refresh token in Keychain/Keystore (this-device-only), access token in memory.
- Presigned upload service with on-device downscale/re-encode (UI for reference profiles comes in Phase 2).
- Design tokens package with automated WCAG contrast tests; accessible components (roles, states, live regions, 48dp targets, Dynamic Type to 200%, non-colour status cues).
- i18n: English, Hindi, Gujarati with key/placeholder parity tests.

## 2. Architecture decisions
ADR-001…011 in [docs/adr](adr/README.md). Deviations from Phase 0: **npm workspaces instead of pnpm** (ADR-009); **dark-theme accent `#6D4AF6`** for filled buttons because the suggested `#7C5CFC` fails WCAG AA with white text (4.38:1) — `#7C5CFC` kept as decorative brand colour; API types generated with `openapi-typescript` (run in isolation — it declares a TypeScript 5 peer) with hand-written RTK endpoints.

## 3. Tests executed (all run on 2026-11-28)

| Suite | Command | Result |
|---|---|---|
| Backend tests (real PostgreSQL 16, fakeredis, moto) | `uv run pytest` | **41 passed** |
| Backend lint / format / types | `ruff check`, `ruff format --check`, `mypy --strict` | clean |
| Migration drift | `alembic check` (in tests) | no drift |
| Backend dependency audit | `pip-audit --strict` | no known vulnerabilities |
| Mobile unit/component tests | `jest --ci` | **27 passed** |
| Mobile typecheck / lint | `tsc --noEmit`, `expo lint` | clean |
| Expo dependency health | `expo-doctor` | 20/20 checks passed |
| Production JS bundles | `expo export -p android -p ios` | both compiled (Hermes, ~5.6 MB) |
| Token contrast | `node --test` | 6 passed |
| npm audit | `npm audit` | 22 moderate (transitive `glob`/`minimatch` in Jest & Expo tooling), 0 high/critical |

Security-relevant cases covered: refresh-token replay, revoked-session access, expired/forged/wrong-audience JWTs, BOLA on media and sessions, mass-assignment (`role`), validation errors never echoing passwords, spoofed file types, pixel bombs, EXIF/GPS removal, consent withdrawal, append-only enforcement, account-squatting on social link, single-flight refresh on the client.

## 4. Not verified / outstanding (honest status)
1. **No on-device run yet.** This machine has no Android SDK/emulator, no Docker, and iOS needs EAS or a Mac. The milestone exit criterion "register → consent → upload on emulator/simulator" is met only at API-integration and unit level. Docker Compose and the Dockerfile are untested locally.
2. **CI not yet executed** — there is no Git remote; workflows run once pushed to GitHub.
3. **Moderation uses the mock adapter** (refused in production by config). A real provider needs your approval (Phase 2).
4. **Google/Apple sign-in buttons not yet in the app**: backend verification is done; the client needs OAuth client IDs and developer accounts.
5. **OpenTelemetry tracing and pre-commit hooks** are not configured yet (structured logs only) — moved to Phase 2 backlog.
6. **Account purge worker** (actual data erasure after deletion request) is Phase 5; today the account is locked and sessions revoked.
7. Hindi/Gujarati strings are drafts needing native-speaker review; legal documents are placeholder **drafts**.
8. Behind a load balancer, uvicorn `--forwarded-allow-ips` must be set so per-IP rate limits see real client IPs.
9. Registration returns `409 EMAIL_TAKEN` (rate-limited) — a deliberate usability trade-off over full enumeration resistance; revisit with legal/security review.

## 5. Operating cost to date
$0 — no paid services or cloud resources were provisioned.

## 6. Next steps (Phase 2 — Core AI photoshoot MVP)
Approval needed first: (a) AI provider keys with spend caps for the Gemini/OpenAI bake-off and a real moderation provider; (b) whether to install Android Studio + an emulator (or provide a test device) so on-device E2E can start.

Then: reference profiles & upload UI, destinations + scene analysis, pose template library (original assets, incl. seated poses), generation job pipeline with credit reserve/settle/refund, stage-based progress, gallery, structured instructions, saved poses, basic capture & compare, OpenTelemetry, pre-commit hooks.
