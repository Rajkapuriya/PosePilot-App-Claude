# ADR-015: Guided camera on VisionCamera 5, MoveNet and a pure guidance engine
**Status:** Accepted, pending device verification · 2026-11-30

**Decision:**
- VisionCamera 5.2.5 + its GPU resizer + `react-native-fast-tflite` 3.0.1 running MoveNet SinglePose Lightning int8 (Apache 2.0, bundled, SHA-256 recorded). Versions are pinned exactly.
- Frames are resized, analysed and disposed on the camera thread. Only 17 keypoints and two brightness averages reach JavaScript. Nothing is recorded or uploaded. Rate is capped near 12 Hz and backs off when inference is slow.
- Matching, framing, the state machine, speech timing and auto-capture are pure functions with explicit time, so they are fully unit-tested. Comparison uses limb directions in real proportions, so body size and distance do not matter. Nothing assesses appearance.
- No score is shown unless at least 60% of the required limbs are visible. Seated and half-body poses are judged on the upper body only.
- Auto-capture is always opt-in, aborts when the pose is lost, and has a cooldown.
- Overlay uses plain views instead of Skia (planned in Phase 0): about 30 elements at 12 Hz does not justify another large native dependency. Revisit if device profiling disagrees.

**Deferred:** live matching for two people (MoveNet MultiPose uses dynamic input sizes that need separate work); landscape capture UI (landscape poses are re-fitted to the portrait frame); refining authored keypoints from accepted previews.

**Consequences:** Android 8.0 (API 26) becomes the minimum. VisionCamera 5 is developed against React Native 0.85 while this app uses 0.88, and `expo-doctor` reports `react-native-fast-tflite` as untested on the New Architecture. Both must be confirmed by a real build and device run; the doctor finding is deliberately **not** suppressed until then.
