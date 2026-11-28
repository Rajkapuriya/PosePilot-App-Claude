# 06 — API Specification (`/api/v1`)

The authoritative contract will be the generated OpenAPI 3.1 document (`/api/v1/openapi.json`), from which `packages/api-client` (RTK Query) and the admin client are generated. This document fixes conventions and the endpoint inventory.

## Conventions
- **Auth:** `Authorization: Bearer <access JWT>` (10 min, `aud=mobile|admin`). Refresh via rotating opaque token (30 days, sliding; reuse → family revoked).
- **Ownership:** every resource lookup is scoped `WHERE owner_id = :current_user` in repositories; non-owned IDs return **404** (not 403) to avoid enumeration.
- **Idempotency:** `Idempotency-Key` header required on `POST /photoshoots/{id}/generate`, `/poses/{id}/regenerate`, `/billing/verify-purchase`, `/captures`; stored 24 h with response.
- **Pagination:** cursor-based `?limit=20&cursor=…` → `{ items, next_cursor }`.
- **Errors (RFC 9457 problem+json):** `{ type, title, status, code, detail, request_id, errors?[] }` with stable `code`s, e.g. `INSUFFICIENT_CREDITS`, `CONSENT_REQUIRED`, `MEDIA_REJECTED_QUALITY`, `MEDIA_REJECTED_POLICY`, `GENERATION_DISABLED`, `RATE_LIMITED`.
- **Rate limits:** Redis sliding window; headers `RateLimit-*`. Auth endpoints: 5/min/IP+email; generation: plan-configured per hour/day.
- **Versioning:** breaking changes → `/api/v2`; additive changes only within v1. Mobile sends `X-App-Version`; server can return `426` with min-version for forced upgrade.

## Endpoint inventory (brief §10 + required expansions)
**Auth**: `POST /auth/register` · `/auth/login` · `/auth/refresh` · `/auth/logout` · `/auth/logout-all` · `/auth/social` (google|apple id_token) · `/auth/guest` · `/auth/guest/upgrade` · `/auth/verify-email` · `/auth/resend-verification` · `/auth/forgot-password` · `/auth/reset-password` · `GET /auth/sessions` · `DELETE /auth/sessions/{id}`

**User & privacy**: `GET|PATCH|DELETE /users/me` · `POST /users/me/age-attestation` · `GET|POST /users/me/consents` · `POST /users/me/data-export` · `GET /users/me/data-requests` · `POST /users/me/deletion-request` · `POST /users/me/deletion-request/cancel` · `GET|PUT /users/me/preferences` · `POST|DELETE /users/me/push-tokens`

**Media**: `POST /media/upload-url` (kind, mime, bytes, sha256 → presigned PUT, 5 min, content-length/type bound) · `POST /media/confirm-upload` (→ async validation; returns `status=pending`) · `GET /media/{id}` (metadata + short-lived signed GET) · `DELETE /media/{id}`

**Reference profiles**: `GET|POST /reference-profiles` · `GET|PATCH|DELETE /reference-profiles/{id}` · `POST /reference-profiles/{id}/images` · `DELETE /reference-profiles/{id}/images/{imageId}`

**Destinations**: `POST|GET /destinations` · `GET|PATCH|DELETE /destinations/{id}` · `POST /destinations/{id}/analyze` (async, small credit cost configurable, default 0) · `GET /destinations/{id}/analysis`

**Photoshoots & generation**: `POST|GET /photoshoots` · `GET|PATCH|DELETE /photoshoots/{id}` · `POST /photoshoots/{id}/generate` → `202 {job_id}` · `GET /generation-jobs/{id}` (stage, per-pose statuses) · `POST /generation-jobs/{id}/cancel` · `GET /poses/{id}` · `POST /poses/{id}/regenerate` · `GET /poses/{id}/instructions?locale=` · `POST|DELETE /poses/{id}/favorite` · `GET /poses/{id}/instruction-card` (rendered PNG/PDF)

**Pose library**: `GET /pose-templates?environment=&occasion=&style=&participants=&posture=&difficulty=&orientation=&accessibility=&q=` · `GET /pose-templates/{id}` · `GET /pose-packs/offline` (signed bundle manifest) · `GET /styles`

**Captures**: `POST /captures` · `GET /captures` · `GET|DELETE /captures/{id}` · `POST /captures/{id}/analyze` (server composition/lighting feedback) · `POST /captures/{id}/feedback` (user rating/success) · `POST /captures/{id}/comparison-export`

**Collections & trips**: `GET|POST /collections` · `GET|PATCH|DELETE /collections/{id}` · `POST|DELETE /collections/{id}/items` · `GET|POST /trips` · `GET|PATCH|DELETE /trips/{id}` · `POST /trips/{id}/destinations` · `POST /trips/{id}/share` (expiring share link to pose guides only — never reference photos)

**Billing**: `GET /billing/plans` · `GET /billing/entitlements` · `GET /billing/credits` · `GET /billing/transactions` · `GET /billing/credit-usage` · `POST /billing/verify-purchase` · `POST /billing/restore` · `POST /billing/webhooks/revenuecat` (secret header + event-id dedupe + timestamp window)

**Notifications**: `GET /notifications` · `POST /notifications/{id}/read` · `POST /notifications/read-all`

**Support**: `POST /support/tickets` · `GET /support/tickets` · `GET /support/tickets/{id}` · `POST /reports/content` (categories: inappropriate, incorrect_ai, unauthorized_likeness, impersonation, copyright, minor_safety) · `POST /feedback` · `GET /help/articles` · `GET /legal/documents/{type}?locale=` · `GET /config/app` (remote config, feature flags, min version)

**Admin (`/admin/*`, admin audience + MFA + RBAC)**: users, roles, subscriptions, credit adjustments (dual-approval above threshold), generation jobs & DLQ replay, cost dashboard, feature flags, plan/pricing config, moderation queue, support tickets, consent records, data requests, legal versions, audit log search, access-grant (break-glass) requests, system health.

## Example: generation job response
```json
{
  "id": "0193…", "status": "rendering", "stage": "rendering",
  "requested_count": 4, "delivered_count": 1,
  "poses": [{"id":"…","status":"delivered","preview_url":"https://…sig…","expires_in":600,"is_ai_generated":true},
            {"id":"…","status":"rendering"}],
  "credits": {"reserved": 4, "settled": 1, "refunded": 0},
  "updated_at": "2026-11-28T10:00:00Z"
}
```
