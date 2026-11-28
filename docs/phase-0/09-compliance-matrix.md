# 09 — Compliance Matrix (initial)

> **Not legal advice. Not a compliance certification.** Each row needs verification against current official sources and qualified counsel in each launch jurisdiction. Owner/review-date columns are placeholders to be assigned.

| ID | Requirement | Jurisdiction / source | Applicability | Planned implementation | Evidence | Owner | Review |
|---|---|---|---|---|---|---|---|
| C-01 | Notice + consent for personal data processing; purpose limitation; withdrawal as easy as giving | India DPDP Act 2023 + DPDP Rules (verify commencement dates of each provision) | High (India launch) | Consent screen (#7), granular purposes, consent_records, withdraw in Privacy settings | Consent logs, screenshots | Legal/PM | TBD |
| C-02 | Data Principal rights: access, correction, erasure, grievance redressal; Consent Manager interop | DPDP | High | Export/deletion/correction requests; grievance officer contact placeholder; SLA tracking | data_requests table | Legal | TBD |
| C-03 | Children's data: verifiable parental consent; no tracking/targeted ads to children | DPDP §9 | High → mitigated by 18+ only policy | Age attestation, block on <18, minor-presence block on generation | | Legal | TBD |
| C-04 | Lawful basis, DPIA, Art. 9 special-category analysis (photos = biometric only if processed for unique identification — we don't; still treat as high risk) | EU GDPR / UK GDPR | Medium (if EU/UK users) | DPIA document; no identification processing (ADR-008); RoPA; DPA with processors; SCCs/IDTA for transfers | DPIA, RoPA | DPO | TBD |
| C-05 | EU AI Act transparency for synthetic content (Art. 50 — machine-readable marking & disclosure; verify application dates) | EU | Medium | AI badge, provenance metadata (C2PA/SynthID where available), labelled exports | | Eng | TBD |
| C-06 | Notice at collection, right to know/delete/correct, sensitive PI limits, no sale/share without opt-out | CCPA/CPRA + other US state laws | Low–Med | Privacy policy sections, "Do not sell/share" (we don't sell), deletion flow | | Legal | TBD |
| C-07 | Biometric privacy (written consent, retention schedule) | Illinois BIPA, Texas CUBI, Washington | Med if US | Avoid biometric identifiers/templates entirely; counsel confirms no face geometry stored; consider geo-excluding until reviewed | Architecture review | Legal | TBD |
| C-08 | COPPA | US | Low (18+ only, not child-directed) | Age gate, no child-directed content | | Legal | TBD |
| C-09 | Account deletion in-app | Apple 5.1.1(v), Google Play account deletion + web deletion URL | **Mandatory** | Screen #39 + web form | Store review | PM | TBD |
| C-10 | IAP for digital goods; subscription disclosure (price, period, renewal, cancel) | Apple 3.1.x, Play Payments policy | **Mandatory** | RevenueCat; paywall shows full terms; restore purchases | | PM | TBD |
| C-11 | Sign in with Apple when offering third-party login on iOS | Apple 4.8 | Mandatory (if Google sign-in on iOS) | Apple sign-in | | Eng | TBD |
| C-12 | UGC/AI content: moderation, reporting, blocking abusive users, AI content policies | Apple 1.2, Google Play AI-generated content policy | Mandatory | Input/output moderation, in-app report on every AI output, admin moderation queue | | T&S | TBD |
| C-13 | Privacy nutrition label / Data safety form; privacy manifest (required-reason APIs) | Apple / Google | Mandatory | Data inventory → declarations; `PrivacyInfo.xcprivacy` | | Eng/Legal | TBD |
| C-14 | Permission purpose strings; just-in-time requests | Apple / Google | Mandatory | Localised `NSCameraUsageDescription` etc. | | Eng | TBD |
| C-15 | ATT if tracking across apps | Apple | Avoid (no cross-app tracking) | No IDFA, no ad SDKs | | PM | TBD |
| C-16 | Consumer protection: transparent pricing, no dark patterns, grievance officer, refund/cancellation info | India Consumer Protection (E-Commerce) Rules 2020; CCPA Guidelines on Dark Patterns 2023; EU consumer law/DSA where relevant | High | Honest paywall, easy cancel guidance, grievance contact | | Legal | TBD |
| C-17 | IT Act 2000 / IT Rules 2021 intermediary due diligence; CERT-In directions | India | Med | Grievance officer, takedown workflow, incident logging/retention | | Legal | TBD |
| C-18 | Copyright/takedown; likeness/personality rights complaints | Global; DMCA (US), IT Rules (IN) | High | Report flows, takedown policy, admin workflow | | T&S | TBD |
| C-19 | AI provider terms: no real-person deceptive imagery, minors, consented likeness; commercial use | Each provider's usage policy | Mandatory | Ownership/authorisation attestation; provider policy alignment review | | Legal | TBD |
| C-20 | Accessibility | WCAG 2.2 AA principles; EU Accessibility Act (verify scope for consumer apps), RPwD Act (India) | Med | Accessibility test plan | | QA | TBD |
| C-21 | Trademark clearance for name "PosePilot AI" | IN, US, EU registries | **Before branding spend** | Configurable brand; clearance search | | Legal | TBD |
| C-22 | Open-source & asset licence inventory | — | Mandatory | `docs/licences.md` generated in CI | | Eng | TBD |

**Legal drafts (Phase 5):** the 14 documents listed in brief §14.I will be produced with placeholders and the header *"DRAFT — requires review by qualified legal counsel before publication."*
