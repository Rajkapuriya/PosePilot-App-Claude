# 02 — Technology Stack & Architecture Decision Records

Exact versions are pinned at Phase 1 start after checking official release notes and compatibility matrices (Expo SDK ↔ React Native ↔ Reanimated ↔ VisionCamera). Versions are **not** guessed here.

## Mobile
| Concern | Choice | Why |
|---|---|---|
| Framework | React Native (New Architecture) + **Expo (latest stable SDK)** with **development builds / EAS** | Managed config, OTA updates, EAS builds; dev builds allow native modules. Expo Go is **not** used for camera/CV. |
| Language | TypeScript `strict` | Brief requirement |
| Navigation | **Expo Router** | File-based, typed routes, deep links (sharing pose guides) out of the box |
| State | Redux Toolkit + **RTK Query** (server cache) | Brief; RTK Query codegen from OpenAPI |
| API client | `@rtk-query/codegen-openapi` from backend OpenAPI | Typed, single source of truth |
| Forms | React Hook Form + Zod | Brief |
| Camera | **react-native-vision-camera** + frame processors (worklets) | Only mature RN camera exposing per-frame processing |
| On-device pose | **react-native-fast-tflite** running **MoveNet** (SinglePose Lightning/Thunder; MultiPose Lightning for couples) — MediaPipe Pose Landmarker via custom native module as Phase 3b upgrade | MoveNet ships as plain TFLite with simple I/O, Apache-2.0; works inside frame processors with GPU/NNAPI/CoreML delegates. MediaPipe gives 33 landmarks + better occlusion handling but needs native bridging. |
| Overlays | React Native Skia | GPU drawing of skeleton/silhouette at frame rate |
| Animation/gesture | Reanimated + Gesture Handler | Brief |
| Secure storage | expo-secure-store (Keychain/Keystore) for refresh tokens | |
| Local cache | react-native-mmkv (non-secret data: prefs, offline pose pack index) | |
| Images | expo-image (caching, blurhash) ; expo-image-manipulator (pre-upload resize/strip) | |
| Voice guidance | expo-speech (device TTS, localised) | On-device, free, offline |
| Haptics | expo-haptics | |
| Billing | **RevenueCat** (react-native-purchases) | Store-compliant IAP + server webhooks |
| i18n | i18next + react-i18next + expo-localization; ICU plurals; RTL-ready | |
| Errors/crash | Sentry (RN SDK) with PII scrubbing | |
| Analytics | PostHog (self-host option) or similar, behind an `AnalyticsPort` | Privacy-configurable; no images/PII |
| Tests | Jest + RN Testing Library; **Maestro** E2E | Maestro is simpler & more stable with Expo dev builds than Detox |

## Backend
| Concern | Choice | Why |
|---|---|---|
| Runtime | **Python 3.12** | Current, typing features; 3.8 locally must be upgraded |
| API | FastAPI + Pydantic v2 | Brief; OpenAPI generation |
| ORM / migrations | SQLAlchemy 2.x (async, asyncpg) + Alembic | |
| DB | PostgreSQL 16+ | JSONB for AI outputs, strong constraints |
| Cache / rate limit / locks | Redis 7 | |
| Task queue | **Celery** (Redis broker for MVP; SQS option in prod) with separate queues: `ai.generate`, `ai.analyze`, `media`, `notify`, `maintenance`, `dlq` | Mature retries, time limits, revocation (cancel) |
| Auth | Own JWT (short-lived access 10 min) + opaque rotating refresh tokens stored hashed; Argon2id (`argon2-cffi`); Google/Apple ID-token verification server-side | No vendor lock-in; full control of deletion/rotation |
| Storage | S3-compatible (AWS S3; **MinIO** locally) with presigned PUT/GET, SSE-KMS | |
| Image processing | Pillow + `pillow-heif`; `python-magic`/signature sniffing | EXIF strip, orientation normalisation |
| Observability | OpenTelemetry → (Grafana Cloud / AWS X-Ray) ; structlog JSON logs; Sentry | |
| Quality | Ruff (lint+format), **mypy --strict**, Pytest + pytest-asyncio + testcontainers, Bandit/pip-audit | |
| Packaging | **uv** | Fast, lockfile |

## Admin dashboard
React + **Vite** + TypeScript + TanStack Query + generated OpenAPI client + a headless UI kit (Radix) . Served as static SPA behind SSO-only admin auth (separate admin JWT audience, mandatory TOTP/WebAuthn). Rationale: internal tool, no SEO/SSR need; shares OpenAPI types.

## Infrastructure
Docker + Docker Compose (local: api, worker, beat, postgres, redis, minio, mailpit). Prod on **AWS**: ECS Fargate (api + workers autoscaled separately), RDS Postgres, ElastiCache Redis, S3 + CloudFront (signed URLs), Secrets Manager, KMS, SES, CloudWatch. Terraform for staging/prod. GitHub Actions CI. **No paid resources provisioned without explicit approval.**

## Monorepo
pnpm workspaces + Turborepo for JS (`apps/mobile`, `apps/admin`, `packages/api-client`, `packages/design-tokens`, `packages/config`); `backend/` managed by uv. Structure follows section 8 of the brief.

## ADR summary (full ADRs created in `docs/adr/` during Phase 1)
- **ADR-001** Modular monolith + independently scaled Celery workers.
- **ADR-002** Expo dev builds + Expo Router; no Expo Go dependency.
- **ADR-003** On-device pose estimation (MoveNet via fast-tflite); frames never uploaded.
- **ADR-004** Provider-agnostic AI ports (`ImageGenerator`, `SceneAnalyzer`, `InstructionWriter`, `ModerationService`, `QualityJudge`) with Mock adapters isolated to dev/test via DI + config guard (mock is refused when `ENV=production`).
- **ADR-005** Append-only credit ledger with reservations and idempotency keys.
- **ADR-006** Self-hosted auth (JWT + rotating refresh) rather than third-party identity SaaS.
- **ADR-007** RevenueCat as billing aggregator; backend is entitlement authority via webhooks + REST verification.
- **ADR-008** No biometric processing: no face embeddings stored; reference conditioning passes images to provider per-request only.
