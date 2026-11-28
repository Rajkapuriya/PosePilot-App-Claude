# PosePilot AI — Phase 0 Planning Package

Status: **DRAFT — awaiting approval** · Prepared: 2026-11-28 · Product name is temporary and configurable.

| # | Document | Purpose |
|---|----------|---------|
| 01 | [Product Requirements](01-prd.md) | Vision, personas, journeys, scope, metrics |
| 02 | [Technology Stack & ADRs](02-tech-stack.md) | Final stack with justification |
| 03 | [AI Provider Evaluation](03-ai-provider-evaluation.md) | Generation / vision / pose model comparison |
| 04 | [System Architecture](04-architecture.md) | Components, AI pipeline, on-device CV |
| 05 | [Database Schema & ER](05-database-schema.md) | Entities, relationships, constraints |
| 06 | [API Specification](06-api-spec.md) | `/api/v1` contracts, errors, conventions |
| 07 | [UX Specification](07-ux-spec.md) | Design system, navigation, 45 screens |
| 08 | [Security & Threat Model](08-security-threat-model.md) | STRIDE, OWASP mapping, controls |
| 09 | [Compliance Matrix](09-compliance-matrix.md) | Legal/privacy/platform requirements |
| 10 | [Cost Estimate](10-cost-estimate.md) | Infra + AI unit economics |
| 11 | [MVP Plan & Backlog](11-mvp-plan-backlog.md) | Milestones, epics, acceptance criteria |
| 12 | [Risks, Assumptions & Blockers](12-risks-assumptions.md) | Register of open issues |

## Workspace inspection (2026-11-28)

- Repository: **new / empty** (only a `.qodo/` tool folder). Not a git repository yet.
- Node.js **22.14.0** — OK for Expo / React Native tooling.
- Python **3.8.3** — **BLOCKER**: EOL; backend targets Python 3.12.
- Docker — **not installed** — **BLOCKER** for local Postgres/Redis (alternatives in doc 12).
- Git 2.55 — OK.

## Decisions needed before Phase 1

See the "Approval checklist" at the end of [11-mvp-plan-backlog.md](11-mvp-plan-backlog.md#approval-checklist).

> Nothing in this package constitutes legal advice or a compliance certification. All legal items require qualified review.
> Model names, capabilities and prices reflect knowledge at drafting time and **must be re-verified against official provider docs** before any integration or commitment.
