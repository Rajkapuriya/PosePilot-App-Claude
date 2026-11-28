# 03 — AI Provider Evaluation

> ⚠️ Based on knowledge at drafting time. Before integration, verify on each provider's official docs: current model IDs, multi-reference support, pricing, data retention / training defaults, commercial terms, regional availability (incl. India), and content policies regarding real-person likeness. Prices below are **indicative only**.

## 1. Capability needs
| Capability | Where | Notes |
|---|---|---|
| Reference-conditioned image editing (person + scene) | Server | Hardest requirement; likeness preservation is best-effort, never identity verification |
| Pose conditioning | Server | Native in ControlNet/OpenPose pipelines; prompt-only in hosted multimodal models |
| Scene understanding → structured JSON | Server | Vision LLM with JSON-schema output |
| Instruction writing → structured JSON | Server | Text/vision LLM, schema-validated |
| Moderation (input + output) | Server | Dedicated moderation endpoint + provider-side filters |
| Pose estimation (live) | **Device** | MoveNet / MediaPipe |
| Pose extraction from generated preview | Server | MediaPipe/MoveNet in Python → target keypoints for live guidance |
| Image quality checks | Server (+ light on-device) | Classic CV (Laplacian blur, histogram exposure) + detector for person presence |

## 2. Image generation / editing candidates
| Option | Multi-reference editing | Pose control | Scene preservation | Indicative cost / image | Commercial use | Privacy/retention | Verdict |
|---|---|---|---|---|---|---|---|
| **Google Gemini image model** (2.5 Flash Image generation or successor) | Yes — multi-image composition/editing | Prompt only (can pass a pose sketch image as reference) | Good at editing given scene | ~US$0.04 | Paid API tier permits; SynthID watermark embedded | Paid tier: not used for training (verify); check India availability | **Primary MVP candidate** |
| **OpenAI GPT Image model** (gpt-image-1 or successor) | Yes — multiple input images on edit endpoint | Prompt + optional mask | Good with mask | ~US$0.04–0.19 by quality/size | Permitted per usage policies | API data not used for training by default; 30-day abuse retention (ZDR on request) | **Secondary / fallback** |
| **FLUX.1 Kontext [pro/max]** via Black Forest Labs API | Reference editing (single input historically; verify multi) | Prompt | Strong in-context editing | ~US$0.04–0.08 | API output commercial OK; **FLUX.1 [dev] open weights are non-commercial** — would need commercial licence | Check BFL DPA | Evaluate in bake-off |
| **SDXL + ControlNet (OpenPose) + IP-Adapter**, self-hosted | Yes (IP-Adapter) | **Explicit skeleton control** | Inpainting w/ masks | GPU cost ~US$0.01–0.03 at scale, but fixed GPU spend + MLOps | SDXL OpenRAIL++ permits commercial; verify each ControlNet/IP-Adapter checkpoint licence; *avoid face-ID adapters relying on face embeddings (ADR-008)* | Full control, data never leaves our infra | **Phase 6+ cost optimisation**, not MVP |

**Recommendation:** Build the `ImageGenerator` port with **Gemini** and **OpenAI** adapters in Phase 2; run a blind bake-off on the authorised evaluation set (doc 11, E-AI-EVAL) measuring scene preservation, pose feasibility, likeness consistency (human-rated, no biometric matching), artifact rate, latency, cost per *accepted* image. Choose primary + fallback via feature flag; circuit breaker fails over automatically.

**Pose conditioning in hosted models:** we render the planned pose as a neutral stick-figure/mannequin image and pass it as an additional reference with an instruction to match the body pose. Effectiveness must be measured; if too weak, ControlNet pipeline moves earlier.

## 3. Vision / text LLM (scene analysis, pose planning, instructions, quality judge)
| Option | Structured output | Vision | Notes |
|---|---|---|---|
| Gemini Flash-class | JSON schema mode | Yes | Low cost, same vendor as image gen (one DPA) |
| OpenAI GPT-4.x/5-class mini | Structured Outputs (strict JSON schema) | Yes | Strong schema adherence |
| Anthropic Claude (Haiku/Sonnet-class) | Tool-use / structured outputs | Yes | Strong instruction following; option for vendor diversity |

Recommendation: `SceneAnalyzer` + `InstructionWriter` on a low-cost vision model with strict JSON schema; Pydantic re-validation on our side; 1 repair retry, then fail closed. Image text is treated as untrusted (prompt-injection guard: system prompt pins task, no tools exposed, output schema allows no free-form actions).

## 4. Moderation
- Input: provider moderation endpoint (e.g. OpenAI omni-moderation — free at time of writing; verify) + **minor-presence heuristic** (person-detector + vision-LLM "does image appear to contain a child?" → **block generation**, allow only non-AI guidance). Never used to determine account age.
- Output: same moderation on generated previews + provider safety signals. Blocked results are refunded and logged (no image retained beyond review window).

## 5. On-device pose estimation
| Model | Keypoints | Multi-person | Licence | Integration |
|---|---|---|---|---|
| MoveNet SinglePose Lightning / Thunder | 17 | No | Apache-2.0 | TFLite via fast-tflite ✅ |
| MoveNet MultiPose Lightning | 17 × ≤6 | Yes | Apache-2.0 | TFLite ✅ (couple mode) |
| MediaPipe Pose Landmarker (lite/full/heavy) | 33 + world coords | Up to N | Apache-2.0 | Native module (Android Tasks / iOS Tasks) — Phase 3b |
| Apple Vision `VNDetectHumanBodyPoseRequest` | 19 | Yes | Platform | iOS-only native fallback |

## 6. Decision gates
Provider selection is finalised after the Phase 2 bake-off; **any paid API key creation requires your approval** and a spend cap configured in the provider console + our `provider_budget` limits.
