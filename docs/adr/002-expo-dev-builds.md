# ADR-002: Expo development builds + Expo Router
**Status:** Accepted · 2026-11-28
**Context:** Camera frame processing, MMKV (Nitro) and secure storage need native modules not available in Expo Go.
**Decision:** Expo SDK 58 with Continuous Native Generation (`ios/`/`android/` are generated, never edited), EAS development/staging/production profiles, Expo Router file-based navigation with `Stack.Protected` guards.
**Consequences:** Developers install a dev client once per native change. iOS builds on Windows go through EAS cloud builds.
