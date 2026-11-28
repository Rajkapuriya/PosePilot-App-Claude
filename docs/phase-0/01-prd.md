# 01 — Product Requirements Document

## 1. Vision
Help people capture better **authentic** photographs in the real world. AI previews are a planning aid; the product succeeds only when a real photo is taken and the user is satisfied with it.

**North-star metric:** successful real-world photography sessions per active user (session = ≥1 real capture saved **and** positive user feedback; generation alone never counts).

## 2. Problems → Product answers
| Problem | Answer |
|---|---|
| Don't know how to pose | Pose library + personalised previews with step-by-step instructions |
| Don't know what suits a location | Scene analysis → location-specific pose plans |
| Companion can't photograph well | "Photographer instructions" + guided camera for the person holding the phone |
| Solo travellers | Tripod / timer / hands-free voice mode |
| Many failed attempts | Live skeleton alignment + framing/horizon/lighting feedback |
| Pro photographers unaffordable | Low-cost credits / trip pass |

## 3. Personas
1. **Solo traveller (primary MVP)** — tripod/timer, wants reliable full-body shots.
2. **Couple** — one partner photographs the other; needs photographer guidance.
3. **Creator** — repeatable style, portrait/vertical framing, batch poses per location.
4. **Casual event attendee** — quick suggestions, minimal setup, often offline-ish.
5. **Limited-mobility user** — seated/accessible poses, voice guidance, no time pressure.

## 4. MVP scope (Phases 1–4)
**In:** email + Google + Apple sign-in, guest mode (limited), consent flow, 18+ eligibility, reference profiles (self only at MVP; "authorised others" behind a feature flag), destination upload/capture, scene analysis, 3–6 personalised previews, structured instructions, voice guidance, live camera with on-device pose estimation (solo first; couple = 2 subjects), timer/auto-capture (opt-in), capture & compare, collections, trips (basic), credits + subscriptions + trip pass via RevenueCat, notifications, privacy self-service (export/delete), support/reporting, admin dashboard (core), EN/HI/GU.

**Out of MVP (flagged / later):** groups >2 in live guidance, video guidance, social feed/community, marketplace, B2B, camera SDK, precise location, model training on user data.

## 5. Core user journey (happy path)
```mermaid
flowchart LR
  A[Install] --> B[Welcome + onboarding] --> C[Sign in / guest] --> D[Age + consent]
  D --> E[Add reference photos] --> F[Add destination] --> G[Scene analysis]
  G --> H[Configure style/pose] --> I[Generate 3-6 previews]
  I --> J[Pick pose + read instructions] --> K[Guided live camera]
  K --> L[Capture] --> M[Compare AI vs real + feedback] --> N[Save / share]
  N --> O[Rate session] --> P((Successful session))
```
Alternative paths: (a) **No AI generation** — library pose → guided camera (free, offline-capable); (b) generation failure → automatic credit refund → retry/regenerate; (c) permission denied → explained fallback (upload instead of capture).

## 6. Functional requirements (summary — detailed AC in doc 11)
Modules A–L of the brief are adopted as-is. Product rules that sharpen them:
- **FR-1** Reference images: 1 selfie required, 1 full-body recommended, up to 6 per profile; quality checks (resolution ≥ 768px short side, blur, exposure, face/body visible) give *actionable* feedback, never appearance judgements.
- **FR-2** Every generated image is watermarked/labelled "AI preview" in-app, in exports, and carries C2PA/provenance metadata where the provider supplies it.
- **FR-3** Previews are generated asynchronously; the client shows **stage-based** progress (Queued → Analysing scene → Planning poses → Rendering N of M → Checking quality), never fabricated percentages.
- **FR-4** Credits are reserved at job start and settled on completion; failed/cancelled poses are refunded automatically.
- **FR-5** Live pose score = geometric alignment (normalised joint angles + keypoint positions). Shown as a 3-state indicator (Adjust / Almost / Hold) plus a numeric value for users who want it. Low confidence → neutral "Can't see you clearly" message.
- **FR-6** Auto-capture off by default; enabling requires an explicit toggle per session type.
- **FR-7** Permissions requested just-in-time with a pre-permission explainer.
- **FR-8** All user-facing strings via i18n keys; EN, HI, GU at launch.

## 7. Non-functional requirements
| Area | Target (validated on real devices in Phase 6) |
|---|---|
| Cold start (mid-range Android, e.g. 6 GB RAM, 2022 SoC) | < 2.5 s to interactive home |
| Camera preview | ≥ 30 fps preview; pose inference ≥ 10 Hz on mid-range, 15–30 Hz on recent iPhones |
| Guidance latency | < 150 ms from frame to feedback update |
| API p95 (non-AI) | < 300 ms |
| Generation end-to-end | Provider-dependent; target p50 < 60 s for 4 previews; always cancellable |
| Availability | 99.5% API (MVP) |
| Offline | Library poses, saved instructions, basic guidance work offline |
| Accessibility | WCAG 2.2 AA principles; 44×44pt / 48×48dp touch targets |

## 8. Success hypotheses (provisional go/no-go)
≥60% first-session activation · ≥70% preview usefulness (thumbs-up) · ≥50% real-world reproduction success (self-reported + alignment threshold reached) · ≥25% 30-day repeat · 5–10% paid conversion among activated users · positive contribution margin before CAC · zero unresolved severe safety incidents.

## 9. Explicit non-goals / prohibited functionality
Face recognition / identity verification, persistent face embeddings, attractiveness or body scoring, sensitive attribute inference, body reshaping by default, training on customer photos by default, sexualised content, generation involving apparent minors.

## 10. Assumptions (reversible, documented)
- Initial launch market: **India** first, then UK/EU/US (affects compliance priority — needs confirmation).
- Adults only (18+) at launch.
- Single company entity; placeholders used in legal drafts.
