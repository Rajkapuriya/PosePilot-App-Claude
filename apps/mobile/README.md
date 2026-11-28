# @posepilot/mobile

Expo SDK 58 app. Setup and commands: [docs/development.md](../../docs/development.md#mobile).

```
src/app/        Expo Router routes (screens only)
src/features/   Domain logic: auth, privacy, media (API endpoints, state, hooks)
src/components/ Accessible design-system components
src/services/   API client (RTK Query), generated OpenAPI types, local storage
src/i18n/       i18next setup + en/hi/gu locales
src/theme/      Theme hook over @posepilot/design-tokens
src/validation/ Zod schemas mirroring backend rules
tests/          Jest + React Native Testing Library
```
