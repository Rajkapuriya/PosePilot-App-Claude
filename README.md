# PosePilot AI

> Your Personal Photographer, Anywhere. *(Working name — brand, IDs and endpoints are configurable.)*

An AI camera assistant that helps people take better **real** photographs: personalised pose previews for their location, step-by-step instructions, and live on-device pose guidance.

**Status:** Phase 2 (Core AI photoshoot MVP, **mock AI provider**) — see [docs/phase-2-report.md](docs/phase-2-report.md). Not production-ready; legal documents are unreviewed drafts. Phone testing: [docs/device-testing.md](docs/device-testing.md).

## Repository layout

```
apps/mobile/            Expo SDK 58 / React Native 0.88 app (TypeScript strict, Expo Router)
backend/                FastAPI modular monolith + Celery workers (Python 3.12, uv)
packages/design-tokens/ Shared design tokens with WCAG contrast tests
packages/api-schema/    Generated OpenAPI document (source for typed clients)
docs/phase-0/           Product, architecture, security, compliance and cost planning
docs/adr/               Architecture decision records
docker-compose.yml      Local stack: Postgres, Redis, MinIO, Mailpit, API, worker
.github/workflows/      CI: backend, mobile, security scanning
```

## Quick start

See [docs/development.md](docs/development.md) for full setup.

```bash
# Backend tests (no Docker needed — uses embedded PostgreSQL)
cd backend && uv sync && uv run pytest

# Full local stack (requires Docker)
docker compose up --build          # API on http://localhost:8000/api/v1/docs

# Mobile
npm install
cp apps/mobile/.env.example apps/mobile/.env   # set EXPO_PUBLIC_API_URL to your LAN IP
npm --workspace @posepilot/mobile test
cd apps/mobile && npx expo run:android         # development build (not Expo Go)
```

## Principles

Privacy-by-design (photos in private storage, EXIF/GPS stripped, no biometric identification, no training on user photos by default) · server-authoritative auth, consent and billing · honest AI labelling · accessibility (WCAG 2.2 AA principles) · no secrets in the repo.
