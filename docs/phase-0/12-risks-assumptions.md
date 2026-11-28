# 12 — Risks, Assumptions, Blockers & Known Limitations

## Blockers
| ID | Blocker | Impact | Resolution |
|---|---|---|---|
| B-1 | Python 3.8.3 installed | Backend can't use FastAPI/Pydantic v2 typing features reliably; 3.8 is EOL | Install Python 3.12 (python.org or `winget install Python.Python.3.12`) + `uv` |
| B-2 | Docker not installed | No local Postgres/Redis/MinIO | Install Docker Desktop (WSL2 backend). Fallback: native PostgreSQL + Memurai/Redis on WSL + MinIO binary |
| B-3 | iOS builds require macOS/Xcode | Can't build/run iOS locally on Windows | EAS Build (cloud) for iOS + a physical iPhone via dev build; or access to a Mac |
| B-4 | AI provider keys / accounts | Real generation impossible until created | Owner creates keys with spend caps; Mock provider used meanwhile |
| B-5 | Apple/Google developer accounts | Needed for Sign in with Apple, IAP sandbox, push | Owner enrolls (Apple $99/yr, Google $25) |

## Top risks
| ID | Risk | L | I | Mitigation |
|---|---|---|---|---|
| R-1 | Hosted image models don't follow target pose / preserve scene well enough | M | H | Pose-guide reference image, bake-off, ControlNet path; set user expectations ("preview is a guide") |
| R-2 | Likeness drift makes previews feel "not me" | M | H | Multiple references, quality judge, regenerate per pose; never claim exact likeness |
| R-3 | Provider policy restricts editing real people's photos | M | H | Review policies pre-integration; attestation; fallback mannequin-style previews |
| R-4 | Biometric-law exposure (BIPA etc.) | L–M | H | No embeddings/templates; counsel review; possible US-state geo-restrictions |
| R-5 | AI cost exceeds revenue | M | H | Credits, caps, cost-aware model choice, monitoring; no unlimited plans |
| R-6 | On-device CV performance on low-end Android | M | M | Lightning model, throttling, fallback mode, device test matrix |
| R-7 | Guidance accuracy from 2D keypoints (perspective, mirroring, occlusion) | H | M | Angle-based normalised matching, confidence gating, neutral messaging, no precision claims |
| R-8 | Store rejection (AI/UGC, deletion, billing) | M | M | Compliance matrix rows C-09..C-15 checked pre-submission |
| R-9 | Minors in uploaded photos | M | H | Detection heuristic blocks generation; reporting; human review |
| R-10 | Scope size vs timeline | H | M | Strict milestone gating; YAGNI on Phase 7 features |
| R-11 | Dependency churn (Expo SDK ↔ VisionCamera ↔ Reanimated) | M | M | Pin versions, verify compatibility matrices at install, upgrade per SDK cycle |
| R-12 | Trademark conflict on "PosePilot" | M | M | Brand fully configurable; clearance before launch spend |

## Assumptions (reversible)
A-1 Adults only. A-2 India first. A-3 English as base locale; HI/GU translations machine-drafted then human-reviewed. A-4 AWS as cloud (ap-south-1 Mumbai for data residency proximity). A-5 Pose library assets created originally (stick-figure/mannequin renders), no scraped photography. A-6 Single-region deployment for MVP.

## Known limitations (to be disclosed to users)
- Previews are AI-generated approximations; likeness and scene fidelity vary.
- Camera guidance is 2D geometric approximation, not professional or medical posture assessment; distance guidance is relative only.
- Generation time depends on provider load.
- Live guidance initially supports 1–2 people.
