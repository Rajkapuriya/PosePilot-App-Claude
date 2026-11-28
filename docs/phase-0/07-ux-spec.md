# 07 — UX Specification & Design System

## 1. Design principles
Camera-first · photos are the hero (edge-to-edge previews, minimal chrome) · one primary action per screen · honest AI (persistent "AI preview" badge, no fake progress) · calm guidance (one instruction at a time) · accessible by default.

## 2. Design tokens (`packages/design-tokens`, consumed by mobile + admin)
| Token | Dark | Light |
|---|---|---|
| bg.primary | #0B0D12 | #F8F9FC |
| bg.secondary | #161922 | #FFFFFF |
| text.primary | #FFFFFF | #101828 |
| text.secondary | #A0A6B5 | #475467 |
| accent.primary | #7C5CFC | #6A48F5 (darkened for ≥4.5:1 on light text use) |
| accent.secondary | #A78BFA | #7C5CFC |
| success / error / warning | #22C55E / #EF4444 / #F59E0B | #15803D / #B91C1C / #B45309 (AA on light) |

Contrast is verified per pair in CI (token test). Status always uses icon + text, never colour alone.
Spacing: 4 (exception), 8, 12, 16, 24, 32, 40, 48, 64. Radii: 8 / 12 / 20 / full. Type scale (dynamic-type aware, max scale 200% with layout reflow): Display 32, Title 24, Headline 20, Body 16, Label 14, Caption 12. Font: system (SF Pro / Roboto) for performance + Indic script support (Noto Sans Devanagari/Gujarati fallbacks bundled). Motion: 150–250 ms standard easing; all disabled/replaced by fades under Reduce Motion.

## 3. Core components
Button (primary/secondary/ghost/destructive, loading), IconButton (min 44pt), Card, ImageTile (with AI badge slot), Chip/FilterChip, SegmentedControl, Sheet (bottom), Toast/Banner (offline, errors), EmptyState, ErrorState, PermissionGate, Skeleton loaders, ProgressStages, CreditPill, AIBadge, StepList (instructions), Stepper, Avatar, ListItem, FormField (RHF+Zod wired), ConsentToggle, CameraHUD widgets (GuidancePill, AlignmentRing, ThirdsGrid, HorizonLevel, Countdown).

## 4. Navigation
Bottom tabs: **Home · Explore · [Camera] · Collections · Profile**. Camera is a raised centre button (56pt, accent fill, label "Camera" visible and to screen readers). Stacks per tab; modal stack for Photoshoot Studio flow and paywall. Deep links: `posepilot://pose/{id}`, `https://<domain>/g/{shareId}`.

## 5. Screen inventory (states: L=loading E=empty S=success Er=error O=offline P=permission-denied)
| # | Screen | Key content / actions | States |
|---|---|---|---|
| 1 | Splash | Brand, restore session, fetch remote config | L, Er (maintenance redirect) |
| 2 | Welcome | Value prop, "Get started", "I have an account" | S |
| 3 | Onboarding (4 cards) | What it does · AI previews & limits · Live guidance · Privacy; skippable | S |
| 4 | Login | Email/pw, Google, Apple, guest | L, Er, O |
| 5 | Registration | Email, password strength, 18+ attestation | L, Er, O |
| 6 | Password recovery | Request + reset (deep link) | L, S, Er |
| 7 | Consent & privacy setup | Required: Terms+Privacy; separate opt-ins: image processing for AI previews, analytics, marketing; links to docs | S, Er |
| 8 | Home | Greeting, Start photoshoot, Open camera, Upload destination, quick poses, recent/continue session, credits pill, tip | L, E (first-run checklist), O |
| 9 | Reference upload | Guided capture/upload slots (selfie, full-body), ownership attestation, live quality hints | L, Er (quality reasons), P (camera/photos) |
| 10 | Reference profiles | List, add, rename, replace/delete images | L, E, Er |
| 11 | Destination upload | Capture / library / saved; bystander-blur toggle | L, Er, P |
| 12 | Scene analysis | Annotated scene: lighting, zones, hazards, suggested styles | L(stages), Er, O |
| 13 | Style selection | Visual style grid (licensed sample art) | S |
| 14 | Pose configuration | Participants, category, orientation, aspect, difficulty, accessibility, count (3–6), credit cost preview | S, Er (insufficient credits → paywall) |
| 15 | Generation progress | Real stage list, per-pose tiles filling in, cancel, "we'll notify you" | L, Er, partial |
| 16 | Generated gallery | 3–6 tiles with AI badge, favourite, regenerate one | E (all failed → refunded), S |
| 17 | Pose detail | Large preview, difficulty, setup time, "Start guided capture" | S |
| 18 | Instructions | Subject tab / Photographer tab, visual diagrams, voice play | S, O (cached) |
| 19 | Live AI camera | Overlay, guidance pill, grid, horizon, mode switch (solo/couple/tripod), timer, auto-capture toggle, flash/zoom/flip | P (camera/mic), unsupported-device fallback |
| 20 | Capture preview | Retake / keep | S |
| 21 | AI vs actual | Side-by-side / slider, clear labels "AI preview" vs "Your photo" | S |
| 22 | Photo feedback | Alignment, composition, lighting tips, "Try again", rate session | L, S, Er |
| 23 | Explore | Categories, trending styles | L, E, O |
| 24 | Search & filters | Filter sheet (all brief filters) | E (no results) |
| 25 | Saved poses | Grid | E |
| 26 | Trip collections | Trips list | E |
| 27 | Create trip | Name, dates, destinations | Er |
| 28 | Trip details | Destinations, pose plans, offline download, share | L, O |
| 29 | Session history | List with outcome badges | E |
| 30 | Photo album | Real photos; filter AI vs real | E |
| 31 | Subscription plans | Plans with full price, period, renewal terms, cancel instructions, restore | L, Er |
| 32 | Credit purchase | Packs, expiry terms | L, Er |
| 33 | Billing history | Transactions + credit usage | E |
| 34 | Notifications | List, mark read | E |
| 35 | Profile | Avatar, styles, accessibility prefs, links | S |
| 36 | Settings | Theme, language, voice, haptics, notifications granular | S |
| 37 | Privacy settings | Consents toggles, retention, personalisation, delete reference data | S, Er |
| 38 | Data export | Request, status, download (signed, expiring) | L, S |
| 39 | Account deletion | Consequences, subscription warning (cancel in store), confirm by typing | Er |
| 40 | Help center | Searchable articles | O |
| 41 | Support & feedback | Ticket form, report types | S, Er |
| 42 | Legal documents | Versioned docs per locale | L, O |
| 43 | Offline state | Global banner + offline-capable actions | O |
| 44 | Permission-denied | Explanation + "Open Settings" + alternative path | P |
| 45 | Error / maintenance / force-update | Retry, status, store link | Er |

## 6. Live camera HUD layout (portrait)
```
┌────────────────────────────┐
│ ✕   [Solo ▾]   ⚡  ⏱3s  ⟲ │  top bar (safe-area aware)
│  ┊      ┊      ┊           │
│ ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄ │  thirds grid (toggle)
│     ◯ target silhouette    │
│     ╳ live skeleton        │
│ ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄ │
│  ── horizon level ──       │
│ ┌────────────────────────┐ │
│ │ ● Almost — raise right │ │  guidance pill (icon+text+TTS, aria-live polite)
│ │   hand slightly        │ │
│ └────────────────────────┘ │
│ [ref]    ( ◉ )   [auto: off]│  shutter 72pt
└────────────────────────────┘
```

## 7. Accessibility specifics
VoiceOver/TalkBack labels on every control; guidance changes announced via polite live region (rate-limited); camera usable entirely by voice instructions + haptic pulses (1 = adjust, 2 = almost, long = hold/captured); seated pose filter persists from profile; Dynamic Type up to 200%; minimum targets 44pt/48dp; no time-limited interactions without extension (countdown adjustable 3/5/10 s).
