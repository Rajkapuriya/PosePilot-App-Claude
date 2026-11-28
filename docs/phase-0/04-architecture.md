# 04 — System Architecture

## 1. Context
```mermaid
flowchart TB
  subgraph Device[Mobile app - iOS/Android]
    UI[Expo Router UI] --> Store[RTK + RTK Query]
    Cam[VisionCamera] --> FP[Frame processor worklet]
    FP --> TFL[MoveNet TFLite] --> Match[Pose matcher + smoothing] --> Overlay[Skia overlay / TTS / haptics]
  end
  Store -->|HTTPS JWT| API
  Store -->|presigned PUT/GET| S3[(Private S3 + CloudFront signed URLs)]
  subgraph Backend[Modular monolith - stateless]
    API[FastAPI /api/v1] --> Svc[Application services]
    Svc --> PG[(PostgreSQL)]
    Svc --> R[(Redis: cache, rate limit, locks)]
    Svc --> Q[[Celery queues]]
  end
  Q --> W[AI workers] --> Ports[AI ports] --> Adapters[Gemini / OpenAI / BFL / Mock]
  W --> S3
  W --> PG
  RC[RevenueCat] -->|signed webhook| API
  API --> Notif[Notification svc: Expo Push / FCM / APNs, SES]
  Admin[Admin SPA] -->|admin JWT + MFA| API
```

## 2. Backend module layout (domain-oriented)
```
backend/app/
  api/v1/{auth,users,media,references,destinations,photoshoots,generation,poses,captures,collections,trips,billing,notifications,support,admin}.py
  core/        config (pydantic-settings), DI container, errors, logging, telemetry, feature_flags
  security/    jwt, passwords(argon2id), rbac, ownership, rate_limit, webhook_sig
  models/      SQLAlchemy models per domain
  schemas/     Pydantic request/response + AI output schemas
  repositories/ per-aggregate data access
  services/    business logic (CreditService, GenerationService, ConsentService, …)
  providers/   ports.py + adapters/{gemini,openai,bfl,mock}, storage(s3), billing(revenuecat), push, email
  workers/     celery_app, tasks/{generation,analysis,media,notify,retention}
  utils/
```
Rules: API layer → services only; services depend on repository + port **interfaces**; adapters injected by container from config; mock adapters raise at boot if `ENV=production`.

## 3. Generation job state machine
```mermaid
stateDiagram-v2
  [*] --> queued: POST /photoshoots/{id}/generate (Idempotency-Key) + credits reserved
  queued --> validating
  validating --> analyzing_scene
  analyzing_scene --> planning_poses
  planning_poses --> rendering
  rendering --> quality_check
  quality_check --> rendering: retry (max 1/pose, cost-capped)
  quality_check --> writing_instructions
  writing_instructions --> completed: settle credits for delivered poses, refund rest
  validating --> failed: moderation/consent/quality reject → full refund
  rendering --> failed: provider error after retries → refund
  queued --> cancelled
  rendering --> cancelled: refund undelivered poses
  completed --> [*]
  failed --> [*]
  cancelled --> [*]
```
- Each pose is a child task (`generated_poses` rows) so partial success is delivered and billed per pose.
- Cancellation: job flag in DB + Celery revoke; workers check the flag between stages and before each provider call.
- Restart recovery: client re-fetches `GET /generation-jobs/{id}`; push notification on terminal state. A `maintenance` beat task re-queues jobs stuck > timeout and moves poison messages to DLQ.
- Resilience: per-provider circuit breaker (Redis-backed), exponential backoff with jitter, global and per-user concurrency limits, **emergency kill switch** flag `generation.enabled`.

## 4. AI pipeline stages (brief §11) → implementation
1. **Validate** (`media` queue on confirm-upload): magic-byte check (JPEG/PNG/HEIC/WebP only), size ≤ 15 MB, decode with pixel limit (decompression-bomb guard), EXIF orientation applied then **all EXIF/GPS stripped**, re-encode to JPEG/WebP, quality metrics, moderation, minor-presence check. Originals replaced by sanitised version.
2. **Scene analysis** → `SceneAnalysis` Pydantic schema (category, lighting direction/quality, subject zones as normalised bboxes, perspective estimate qualitative, hazards[], distractions[], suggested styles[]). No metric distances.
3. **Pose planning** → deterministic filter of `pose_templates` (participants, accessibility, difficulty, scene tags) + LLM ranking/adaptation → N candidates; feasibility + safety rule engine rejects (e.g. edges, water, roads, climbing).
4. **Preview generation** → `ImageGenerator.edit(references[], scene, pose_guide_image, prompt, size)`.
5. **Quality validation** → `QualityJudge` (vision LLM rubric: scene preserved, anatomy plausible, pose matches, artifacts) + output moderation; extract target keypoints from accepted preview with server-side pose model (stored as JSON for live guidance).
6. **Instructions** → strict JSON schema (brief §11 Stage 6) + localisation pass.
7. **Delivery** → store under `s3://…/users/{uid}/generated/{pose_id}.webp`, provenance metadata, settle ledger in same DB transaction as status update, push notification, usage + cost row per provider call.

## 5. On-device live guidance
```
VisionCamera frame (YUV) → resize 192/256 (vision-camera-resize-plugin) → MoveNet → keypoints[17]{x,y,score}
 → filter score < 0.3 → One-Euro filter (temporal smoothing) → normalise (hip-centre origin, torso-length scale, mirror if front cam)
 → compare vs target: weighted joint-angle error (shoulders, elbows, hips, knees) + normalised position error
 → hysteresis state: ADJUST / ALMOST / HOLD (stable ≥ 800 ms) → single highest-priority instruction (debounced 2 s for TTS)
 → framing: bbox vs rule-of-thirds target, head/feet margins; horizon via device accelerometer (expo-sensors)
 → lighting: mean luminance + backlight heuristic from frame histogram
```
- Throttle inference to 10–15 Hz; drop to 5 Hz on battery saver / thermal warning; pause when app backgrounded.
- If < 60% of required joints are visible → neutral message ("Step back so your whole body is visible"), no score.
- Unsupported device (no GPU delegate / old OS) → static overlay + instructions mode.
- Distance guidance is relative only ("step back a little") from bbox height — never metres.
- Offline: bundled starter pose pack with target keypoints + instructions.

## 6. Credits & billing flow
```mermaid
sequenceDiagram
  participant App; participant RC as RevenueCat; participant API; participant DB
  App->>RC: purchase (StoreKit / Play Billing)
  RC-->>App: customerInfo
  App->>API: POST /billing/verify-purchase {rc_app_user_id}
  API->>RC: GET subscriber (server key)
  API->>DB: tx: upsert purchase, entitlement, ledger GRANT (idempotent on store txn id)
  RC-->>API: webhook (Authorization secret, event id) → same idempotent handler
```
Ledger entry types: `grant`, `reserve`, `settle`, `release`, `refund`, `expire`, `admin_adjust`. Balance = materialised in `credit_balances` row updated in the same transaction with `SELECT … FOR UPDATE`; ledger is append-only (DB trigger blocks UPDATE/DELETE).

## 7. Privacy architecture
- Photos only in private S3; access via 5–15 min signed URLs bound to the owner; admin access requires a "break-glass" justification record + time-boxed grant + audit log.
- Retention jobs: sanitised source images deleted per user retention setting (default: kept until user deletes; destinations/captures user-controlled); provider-side retention documented per DPA.
- Account deletion: soft-lock immediately → async purge (S3 objects, DB rows, caches, RevenueCat alias deletion, analytics person deletion) within 30 days; ledger/financial records retained in pseudonymised form where law requires.
