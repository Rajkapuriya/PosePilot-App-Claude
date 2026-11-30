# Architecture Decision Records

Format: context → decision → consequences. Status is one of Proposed / Accepted / Superseded.

| ADR | Title | Status |
|---|---|---|
| [001](001-modular-monolith.md) | Modular monolith with separately scaled workers | Accepted |
| [002](002-expo-dev-builds.md) | Expo development builds + Expo Router (no Expo Go) | Accepted |
| [003](003-on-device-pose-estimation.md) | On-device pose estimation; frames never uploaded | Accepted |
| [004](004-provider-ports.md) | Provider-agnostic AI/infra ports, mocks refused in production | Accepted |
| [005](005-credit-ledger.md) | Append-only credit ledger with reservations | Accepted (implemented Phase 2; purchases Phase 4) |
| [006](006-self-hosted-auth.md) | Self-hosted auth: short JWT + rotating opaque refresh tokens | Accepted |
| [007](007-revenuecat.md) | RevenueCat for store billing; backend is entitlement authority | Proposed (Phase 4) |
| [008](008-no-biometric-processing.md) | No biometric identification or stored face embeddings | Accepted |
| [009](009-npm-workspaces.md) | npm workspaces instead of pnpm | Accepted |
| [010](010-embedded-postgres-tests.md) | Tests run on real PostgreSQL (embedded locally, service in CI) | Accepted |
| [011](011-consent-model.md) | Purpose-level consent bound to versioned legal documents | Accepted |
| [012](012-generation-pipeline.md) | Resumable per-pose generation with per-pose credit settlement | Accepted |
| [013](013-opt-in-tracing.md) | Opt-in, privacy-preserving OpenTelemetry tracing | Accepted |
| [014](014-gemini-free-tier.md) | Gemini free tier for development, with hard privacy limits | Accepted |
| [015](015-guided-camera.md) | Guided camera: VisionCamera 5, MoveNet, pure guidance engine | Accepted, pending device verification |
