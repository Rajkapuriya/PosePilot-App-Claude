# ADR-014: Gemini free tier for development, with hard privacy limits
**Status:** Accepted · 2026-11-30

**Context:** The owner chose Gemini's free API for now. Google's terms (effective 2026-03-23) and pricing page, read on 2026-11-30, state for unpaid use: submitted content and responses may be used to improve Google products; human reviewers may read them; do not submit sensitive, confidential or personal information; API clients for users in the EEA, Switzerland or the UK may use paid services only; image-generation models are not available on the free tier. Our requirements forbid training on user photos by default.

**Decision:**
- Use Gemini for scene analysis and instruction wording only, through the official SDK. Preview images stay on the mock renderer. Labelling follows the *image* provider, so mock previews stay marked as mock.
- Never send reference photos. On the free tier, send scene photos only with the user's separate, off-by-default research consent, re-checked when the task runs; otherwise use the local mock analyser. The app shows what this means before a place photo is added.
- Downscale scene photos to 1024 px. Instruction requests contain library text and enumerated values only, with no user free text and no text derived from photos.
- Camera settings, timing and English safety notes always come from our own rules. A response that changes the number of safety notes or steps is discarded in favour of the deterministic composer. Output is validated against strict schemas, with one repair attempt.
- `Settings` refuses the free tier in staging and production, and refuses mock images in production.

**Consequences:** Real AI text at no cost during development, and no path by which the free tier reaches real users by accident. Before any external testers: move to the paid tier (inputs not used for training), review the research-consent wording with counsel, and approve a paid image model. Translated safety notes are model output, so native-speaker review is needed before release.
