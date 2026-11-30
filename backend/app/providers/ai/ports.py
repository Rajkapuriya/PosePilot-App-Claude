"""Provider-agnostic AI ports (ADR-004).

Adapters (mock now; Gemini / OpenAI once keys are approved) implement these protocols.
Inputs are already-sanitised images (EXIF/GPS stripped). Adapters must not log image bytes,
prompts containing user text, or credentials.
"""

from dataclasses import dataclass, field
from typing import Any, Protocol

from app.schemas.ai import PoseInstructionsContent, SceneAnalysisResult


class ProviderError(Exception):
    """Permanent failure for this request (do not retry with the same input)."""

    code = "provider_error"


class ProviderTransientError(ProviderError):
    """Timeouts, 5xx, rate limits: safe to retry with backoff."""

    code = "provider_unavailable"


class ProviderPolicyError(ProviderError):
    """Provider safety system refused the request or output."""

    code = "policy"


@dataclass(frozen=True, slots=True)
class ImageInput:
    data: bytes
    content_type: str
    role: str  # "reference" | "scene" | "pose_guide"


@dataclass(frozen=True, slots=True)
class CallMeta:
    provider: str
    model: str
    cost_micros_usd: int = 0


@dataclass(frozen=True, slots=True)
class SceneAnalysisOutput:
    result: SceneAnalysisResult
    meta: CallMeta


@dataclass(frozen=True, slots=True)
class PoseSpec:
    """What the generator should depict; built from a pose template + session settings."""

    slug: str
    title: str
    description: str
    posture: str
    participants: int
    keypoints: dict[str, Any]
    style: str
    orientation: str  # portrait | landscape
    outfit_note: str | None = None


@dataclass(frozen=True, slots=True)
class RenderRequest:
    references: list[ImageInput]
    scene: ImageInput
    pose: PoseSpec
    position: int
    seed: int


@dataclass(frozen=True, slots=True)
class RenderedImage:
    data: bytes
    content_type: str
    meta: CallMeta


@dataclass(frozen=True, slots=True)
class QualityVerdict:
    accepted: bool
    meta: CallMeta
    scores: dict[str, float] = field(default_factory=dict)
    reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class InstructionRequest:
    pose: PoseSpec
    guidance: dict[str, Any]  # authored template guidance
    scene: SceneAnalysisResult | None
    locale: str
    setup_minutes: int
    safety_tags: list[str]


@dataclass(frozen=True, slots=True)
class InstructionOutput:
    content: PoseInstructionsContent
    meta: CallMeta


class SceneAnalyzer(Protocol):
    async def analyze(self, scene: ImageInput, locale: str) -> SceneAnalysisOutput: ...


class ImageGenerator(Protocol):
    async def render(self, request: RenderRequest) -> RenderedImage: ...


class QualityJudge(Protocol):
    async def judge(self, preview: RenderedImage, request: RenderRequest) -> QualityVerdict: ...


class InstructionWriter(Protocol):
    async def write(self, request: InstructionRequest) -> InstructionOutput: ...


@dataclass(frozen=True, slots=True)
class AIProviders:
    name: str
    # Who renders previews. Can differ from `name` (e.g. Gemini text + mock images), and is what
    # decides whether the app must label previews as mock.
    image_provider: str
    scene: SceneAnalyzer
    generator: ImageGenerator
    judge: QualityJudge
    writer: InstructionWriter
    # True when the scene provider may train on inputs: needs the user's research consent.
    scene_trains_on_inputs: bool = False
    scene_fallback: SceneAnalyzer | None = None

    @property
    def is_mock(self) -> bool:
        return self.image_provider == "mock"
