# ADR-008: No biometric processing
**Status:** Accepted · 2026-11-28
**Decision:** No face recognition, identity verification, persistent face embeddings, attractiveness/body scoring or sensitive-attribute inference. Reference images are passed to generation providers per request only. Pose-match scores measure geometric alignment only.
**Consequences:** Reduces exposure under biometric laws (BIPA, GDPR Art. 9, DPDP); likeness preservation is best-effort and must be described as such. Requires legal confirmation per jurisdiction.
