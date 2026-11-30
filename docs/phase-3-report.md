# Phase 3: Guided camera, Gemini (free tier) and Docker-free development: milestone report

Date: 2026-11-30 · Branch: `feat/phase-3-guided-camera` (based on `feat/phase-2-core-mvp`) · Status: **code-complete and passing automated tests. The native camera has never been compiled or run: Phase 3 is not accepted until the device test script passes.**

## 1. Features implemented

**Guided camera (mobile)**
- On-device pose estimation: VisionCamera 5 frames → GPU resize → MoveNet (bundled, Apache 2.0) → 17 keypoints. Frames are disposed on the camera thread; nothing is recorded or uploaded.
- One-Euro smoothing, limb-direction matching in real proportions, mirror tolerance on the front camera, framing guidance, hold detection (800 ms), one instruction at a time.
- Voice (en/hi/gu), haptics, 3/5/10 s timer, opt-in auto-capture, handheld and tripod modes, torch, flip, grid, level hint, light tips (dark, bright, backlit), pinch zoom and tap focus.
- Review: retake, save to phone (write-only permission, asked on tap), or keep (private upload and comparison, with the pose match recorded). Temporary photos are deleted.
- Offline pose pack (42 poses) powering the Camera tab: works without a connection and uses no credits.
- Fallbacks: unsupported device, no camera, denied permission and two-person poses all give steps and a working shutter, with no invented score.

**Gemini, free tier** (ADR-014): scene analysis and localised instructions, with hard privacy limits.

**Docker-free development:** `uv run python -m app.devserver`, plus an end-to-end smoke script.

**Backend:** capture alignment summary (unknown fields such as location are refused), pose-pack export with a freshness test, `check-gemini`.

## 2. Architecture decisions
ADR-014 (Gemini free tier) and ADR-015 (guided camera). Deviations from Phase 0: plain views instead of Skia for the overlay; minimum Android 8.0; two-person live matching and landscape capture UI deferred.

## 3. Tests executed (2026-11-30)

| Check | Result |
|---|---|
| Backend `pytest` (real PostgreSQL) | **92 passed** (28 new) |
| Backend ruff, format, mypy strict | clean |
| Dev server end-to-end over real HTTP (`dev_smoke.py`) | all 8 steps passed |
| Mobile Jest | **62 passed** (27 new) |
| Mobile typecheck, lint | clean |
| Android + iOS JS bundles | both build (6.2 / 6.0 MB); model asset included |
| Frame worklet in the bundle | confirmed compiled as a worklet |
| `expo prebuild` Android (development, production) | succeeds; permissions inspected |
| `expo-doctor` | **19/20**: "Untested on New Architecture: react-native-fast-tflite" |
| pip-audit | no known vulnerabilities |
| npm audit | 22 moderate, 0 high/critical (unchanged) |
| Gemini live call | reached Google and correctly mapped an invalid key. **Not tested with a valid key** |

Gemini tests drive the real SDK against a fake HTTP transport: request shape, key only in the header, downscaling, schema repair and fail-closed, error mapping, safety notes that cannot be dropped or reworded in English, no user text or images in instruction calls, and photos withheld without research consent.

One test run on a cold cache timed out in two existing screens; they pass warm, and the Jest timeout was raised to 20 s because CI always starts cold.

## 4. Security and privacy
- Reference photos never go to Gemini; scene photos only with research consent, re-checked at run time; disclosure shown in the app. Free tier refused in staging and production.
- Dev server: refused outside local; random per-machine secrets; uploads and downloads bound by signature to key, type, size and time; path traversal refused; access logs off. It is reachable on the local network by design, so use a trusted Wi-Fi.
- Android permissions reduced to what is used; verified in the generated manifests.
- Scene analysis now also re-checks image-processing consent at run time.

## 5. Phase 2 defects found and fixed
Listed in [phase-2-report.md](phase-2-report.md#corrections-added-2026-11-30).

## 6. Not verified / outstanding
1. **No native build or device run.** Compile risk: VisionCamera 5 targets React Native 0.85 (we use 0.88) and `react-native-fast-tflite` is unconfirmed on the New Architecture. If either fails, the fallback is a different pose library behind the same `usePoseFrames` interface.
2. **Needs a device to know:** overlay alignment, left/right on the front camera, guidance speed (target ≥ 10 Hz), heat, battery, TalkBack.
3. **CI:** has not run; needs pull requests. The mobile workflow will fail at the `expo-doctor` step until item 1 is confirmed, on purpose.
4. Gemini with a real key; quality of Hindi and Gujarati output (safety notes especially) needs native-speaker review.
5. Preview images are still mock; moderation is still mock.
6. Two-person live matching, landscape UI, server-side keypoint extraction: deferred.

## 7. Operating cost
$0. Gemini free tier within Google's limits; EAS free tier for builds (queue limits apply).

## 8. Next steps
Device test, fix what it finds, then Phase 4 (RevenueCat sandbox, credits purchase, trips, collections, notifications). Phase 4 needs store developer accounts (paid).
