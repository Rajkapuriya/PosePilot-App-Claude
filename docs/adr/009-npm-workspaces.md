# ADR-009: npm workspaces instead of pnpm
**Status:** Accepted · 2026-11-28 (supersedes the pnpm mention in Phase 0 doc 02)
**Context:** pnpm was not installed and React Native/Metro needs hoisting workarounds under pnpm. Expo SDK 52+ configures Metro automatically for npm-workspace monorepos.
**Decision:** Root `package.json` with `workspaces: ["apps/*", "packages/*"]`; app dependencies added with `npx expo install` to get SDK-compatible versions.
**Consequences:** Single lockfile; no custom Metro config. Turborepo caching can be added later if build times warrant it.
