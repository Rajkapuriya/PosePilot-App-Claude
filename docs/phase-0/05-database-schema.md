# 05 — Database Schema & ER Diagram

Conventions: UUIDv7 PKs (`id uuid`), `created_at/updated_at timestamptz` (UTC), soft delete `deleted_at` where restoration matters, FKs `ON DELETE CASCADE` for user-owned content, `RESTRICT` for financial records. Enum-like columns use Postgres enums or CHECK constraints. Sensitive columns (e.g. support message bodies, export download tokens) encrypted with app-level envelope encryption (KMS data key).

## ER diagram (core)
```mermaid
erDiagram
  users ||--|| user_profiles : has
  users ||--o{ auth_identities : "signs in with"
  users ||--o{ user_sessions : has
  users ||--o{ consent_records : gives
  consent_records }o--|| legal_document_versions : "for"
  users ||--o{ media_assets : owns
  users ||--o{ reference_profiles : owns
  reference_profiles ||--o{ reference_images : contains
  reference_images }o--|| media_assets : is
  users ||--o{ destinations : owns
  destinations }o--|| media_assets : image
  destinations ||--o| scene_analyses : analysed
  users ||--o{ photoshoot_sessions : runs
  photoshoot_sessions }o--o{ reference_profiles : uses
  photoshoot_sessions }o--|| destinations : at
  photoshoot_sessions ||--o{ generation_jobs : triggers
  generation_jobs ||--o{ generated_poses : produces
  generated_poses }o--o| pose_templates : "based on"
  generated_poses ||--o| pose_instructions : has
  generated_poses ||--o{ captured_photos : "attempted as"
  captured_photos ||--o{ pose_feedback : receives
  users ||--o{ favorite_poses : marks
  users ||--o{ trips : plans
  trips ||--o{ trip_destinations : includes
  users ||--o{ collections : curates
  collections ||--o{ collection_items : contains
  users ||--o{ subscriptions : holds
  subscriptions }o--|| subscription_plans : of
  users ||--o{ purchases : makes
  users ||--o{ entitlements : has
  users ||--|| credit_balances : has
  users ||--o{ credit_ledger : has
  generation_jobs ||--o{ credit_ledger : "reserves/settles"
  generation_jobs ||--o{ ai_provider_usage : costs
  users ||--o{ notifications : receives
  users ||--o{ moderation_reports : files
  users ||--o{ support_tickets : opens
  users ||--o{ data_requests : requests
```

## Tables (key columns & constraints)
| Table | Key columns | Constraints / indexes |
|---|---|---|
| users | email (citext, nullable for guest), password_hash, status(active/locked/pending_deletion/deleted), role(user/support/moderator/admin/superadmin), is_guest, email_verified_at, dob_attested_over_18_at, locale | unique(email) where not null |
| user_profiles | user_id PK/FK, display_name, preferred_styles text[], accessibility jsonb, retention_days, personalization_enabled, notification_prefs jsonb | |
| auth_identities | user_id, provider(google/apple/email), provider_subject | unique(provider, provider_subject) |
| user_sessions | user_id, refresh_token_hash, family_id, device_name, platform, ip_hash, expires_at, revoked_at, replaced_by | idx(user_id), unique(refresh_token_hash); reuse of a rotated token revokes family |
| media_assets | owner_id, kind(reference/destination/capture/generated/export/instruction_card), storage_key, mime, bytes, width, height, sha256, status(pending/ready/rejected/deleted), quality jsonb, moderation jsonb, is_ai_generated bool | idx(owner_id, kind), unique(storage_key) |
| reference_profiles | owner_id, label, relationship(self/authorised_other), authorisation_attested_at, style_prefs, outfit_prefs | |
| reference_images | profile_id, media_id, role(selfie/full_body/other), position | max 6 per profile (service + trigger) |
| destinations | owner_id, media_id, name, environment_tag, trip_id nullable | |
| scene_analyses | destination_id unique, model, schema_version, result jsonb | |
| photography_styles | slug, i18n_key, active | seed data |
| pose_templates | slug, category, participants_min/max, difficulty, accessibility_tags[], environment_tags[], orientation, target_keypoints jsonb, instructions jsonb, asset_licence, active | GIN on tag arrays |
| photoshoot_sessions | owner_id, destination_id, participants, style_slug, outfit, pose_category, orientation, aspect_ratio, difficulty, accessibility jsonb, status | |
| photoshoot_reference_profiles | session_id, profile_id | PK(session_id, profile_id) |
| generation_jobs | session_id, owner_id, idempotency_key, status, stage, requested_count, delivered_count, provider, error_code, cancel_requested_at, started/finished_at | unique(owner_id, idempotency_key) |
| generated_poses | job_id, template_id, media_id, status, target_keypoints jsonb, quality jsonb, attempt_count, is_favorite (denorm) | |
| pose_instructions | pose_id unique, locale, schema_version, content jsonb (validated) | |
| captured_photos | owner_id, pose_id nullable, media_id, alignment_score numeric, capture_mode, device_meta jsonb (no GPS) | |
| pose_feedback | capture_id, source(system/user), alignment jsonb, composition jsonb, lighting jsonb, user_rating smallint, success bool | |
| favorite_poses | user_id, pose_id or template_id | unique(user_id, pose_id, template_id) |
| trips / trip_destinations | owner_id, name, start/end_date, status; trip_id, destination_id, position | |
| collections / collection_items | owner_id, name; collection_id, item_type, item_id | unique(collection_id,item_type,item_id) |
| subscription_plans | code, kind(free/pack/subscription/trip_pass), store_product_ids jsonb, credits, period, duration_days, limits jsonb, active | configurable, admin-editable |
| subscriptions | user_id, plan_id, status, store, current_period_end, will_renew, original_txn_id | |
| purchases | user_id, store, store_txn_id, product_id, amount_micros, currency, raw_event jsonb (scrubbed) | unique(store, store_txn_id) |
| entitlements | user_id, code, source, active_from, expires_at | |
| credit_balances | user_id PK, available, reserved, version | CHECK(available ≥ 0, reserved ≥ 0) |
| credit_ledger | user_id, type, amount (signed int), balance_after, job_id, purchase_id, idempotency_key, expires_at, reason | unique(idempotency_key); **append-only trigger** |
| ai_provider_usage | job_id, pose_id, provider, model, operation, input_units, output_units, cost_micros_usd, latency_ms, outcome | idx(created_at), idx(provider) |
| provider_budgets | provider, period, limit_micros, spent_micros | |
| notifications / push_tokens | user_id, type, payload jsonb, read_at; user_id, token, platform | |
| legal_document_versions | doc_type, locale, version, content_hash, url, effective_at, requires_reconsent | unique(doc_type, locale, version) |
| consent_records | user_id, purpose(terms/privacy/image_processing/ai_generation/analytics/marketing/research), granted bool, document_version_id, ip_hash, user_agent, created_at | append-only; latest per purpose = current state |
| moderation_reports | reporter_id, target_type, target_id, category, details_enc, status, assigned_to, resolution | |
| support_tickets / ticket_messages | user_id, category, status, priority; body_enc | |
| data_requests | user_id, type(export/deletion/correction), status, due_at, completed_at, artifact_media_id | |
| feature_flags | key, enabled, rollout_pct, rules jsonb | |
| admin_access_grants | admin_id, target_user_id, reason, expires_at | |
| audit_logs | actor_id, actor_role, action, target_type, target_id, metadata jsonb, ip_hash, created_at | append-only, partitioned monthly |

## Invariants
- `credit_balances.available + reserved` equals sum of ledger (verified by nightly reconciliation job → alert on drift).
- Every `generated_poses` row with status `delivered` has exactly one `settle` ledger entry; every non-delivered has a `release/refund`.
- Deleting a user cascades content; financial tables keep `user_id` replaced with a pseudonymous tombstone id.
