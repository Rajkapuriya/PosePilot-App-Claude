# ADR-003: On-device pose estimation
**Status:** Accepted · 2026-11-28 (implementation Phase 3)
**Decision:** MoveNet (Apache-2.0) via react-native-fast-tflite inside VisionCamera frame processors; MediaPipe Pose Landmarker native module as a later upgrade. Camera frames are never uploaded.
**Consequences:** Zero AI cost for live guidance, low latency, stronger privacy. Accuracy limited to 2D geometry; must degrade gracefully on low-end devices.
