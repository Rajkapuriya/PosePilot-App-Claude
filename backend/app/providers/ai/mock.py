"""Mock AI adapters for local development, tests and on-device UI testing.

Nothing here is AI. Results are deterministic, cost nothing, and every image is stamped
"MOCK PREVIEW - NOT AI". Settings refuses `ai_provider=mock` in production (ADR-004).
`MockFaults` lets tests inject failures (transient errors, permanent errors, quality rejects).
"""

import asyncio
import io
from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageStat

from app.providers.ai.instructions import compose_instructions
from app.providers.ai.ports import (
    AIProviders,
    CallMeta,
    ImageInput,
    InstructionOutput,
    InstructionRequest,
    ProviderError,
    ProviderPolicyError,
    ProviderTransientError,
    QualityVerdict,
    RenderedImage,
    RenderRequest,
    SceneAnalysisOutput,
)
from app.schemas.ai import Lighting, SceneAnalysisResult, SubjectZone

PROVIDER = "mock"

# COCO-17 skeleton edges.
EDGES = (
    (5, 6), (5, 7), (7, 9), (6, 8), (8, 10), (5, 11), (6, 12), (11, 12),
    (11, 13), (13, 15), (12, 14), (14, 16), (0, 5), (0, 6),
)  # fmt: skip


@dataclass
class MockFaults:
    transient: dict[int, int] = field(default_factory=dict)  # position -> failures before success
    permanent: set[int] = field(default_factory=set)
    policy: set[int] = field(default_factory=set)
    reject_quality: set[int] = field(default_factory=set)  # judge rejects every attempt
    scene_error: bool = False

    def clear(self) -> None:
        self.transient.clear()
        self.permanent.clear()
        self.policy.clear()
        self.reject_quality.clear()
        self.scene_error = False


def _open(data: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(data))
    img.load()
    return img.convert("RGB")


class MockSceneAnalyzer:
    def __init__(self, faults: MockFaults) -> None:
        self.faults = faults

    def _analyze_sync(self, data: bytes) -> SceneAnalysisResult:
        img = _open(data)
        stat = ImageStat.Stat(img.convert("L"))
        mean, spread = stat.mean[0], stat.stddev[0]
        r, _, b = ImageStat.Stat(img).mean
        quality = "low" if mean < 60 else "hard" if spread > 75 else "soft"
        if mean < 50:
            time_of_day = "night"
        elif r > b * 1.25 and mean < 170:
            time_of_day = "golden_hour"
        else:
            time_of_day = "day"
        landscape = img.width > img.height
        brightness = "dark" if mean < 60 else "bright" if mean > 170 else "evenly lit"
        return SceneAnalysisResult(
            environment="other",
            lighting=Lighting(quality=quality, direction="unknown", time_of_day=time_of_day),
            subject_zones=[
                SubjectZone(label="left third", bbox=[0.18, 0.25, 0.3, 0.7], suitability="good"),
                SubjectZone(label="centre", bbox=[0.35, 0.25, 0.3, 0.7], suitability="ok"),
            ],
            hazards=[],
            distractions=[],
            suggested_styles=["casual", "travel"],
            suggested_orientation="landscape" if landscape else "portrait",
            summary=(
                f"Mock analysis (not AI): a {brightness} scene with {quality} light. "
                "Detailed scene understanding is available once an AI provider is enabled."
            ),
        )

    async def analyze(self, scene: ImageInput, locale: str) -> SceneAnalysisOutput:
        if self.faults.scene_error:
            raise ProviderTransientError("mock scene failure")
        result = await asyncio.to_thread(self._analyze_sync, scene.data)
        return SceneAnalysisOutput(result=result, meta=CallMeta(PROVIDER, "mock-scene-v1"))


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    return ImageFont.load_default(size=size)


def render_mock_preview(
    scene: bytes, keypoints: dict[str, object], title: str, landscape: bool
) -> bytes:
    size = (1024, 768) if landscape else (768, 1024)
    base = ImageOps.fit(_open(scene), size, Image.Resampling.LANCZOS)
    base = Image.blend(base, Image.new("RGB", size, (0, 0, 0)), 0.35)
    draw = ImageDraw.Draw(base)
    w, h = size
    people = keypoints.get("people", [])
    for person in people if isinstance(people, list) else []:
        pts = [(float(x) * w, float(y) * h) for x, y in person]
        for a, b in EDGES:
            draw.line([pts[a], pts[b]], fill=(167, 139, 250), width=max(6, w // 110))
        head = pts[0]
        r = w * 0.035
        draw.ellipse([head[0] - r, head[1] - r, head[0] + r, head[1] + r], outline="white", width=5)
        for x, y in pts[5:]:
            draw.ellipse([x - 6, y - 6, x + 6, y + 6], fill="white")
    banner_h = max(56, h // 14)
    draw.rectangle([0, 0, w, banner_h], fill=(245, 158, 11))
    draw.text(
        (16, banner_h // 2),
        "MOCK PREVIEW - NOT AI",
        fill="black",
        font=_font(banner_h // 2),
        anchor="lm",
    )
    draw.rectangle([0, h - banner_h, w, h], fill=(11, 13, 18))
    draw.text(
        (16, h - banner_h // 2),
        title[:48],
        fill="white",
        font=_font(banner_h // 2 - 4),
        anchor="lm",
    )
    out = io.BytesIO()
    base.save(out, format="JPEG", quality=85, optimize=True)
    return out.getvalue()


class MockImageGenerator:
    """Draws the planned pose as a stick figure over the (dimmed) destination photo."""

    def __init__(self, faults: MockFaults) -> None:
        self.faults = faults

    async def render(self, request: RenderRequest) -> RenderedImage:
        pos = request.position
        remaining = self.faults.transient.get(pos, 0)
        if remaining > 0:
            self.faults.transient[pos] = remaining - 1
            raise ProviderTransientError("mock transient failure")
        if pos in self.faults.permanent:
            raise ProviderError("mock permanent failure")
        if pos in self.faults.policy:
            raise ProviderPolicyError("mock policy refusal")
        data = await asyncio.to_thread(
            render_mock_preview,
            request.scene.data,
            request.pose.keypoints,
            request.pose.title,
            request.pose.orientation == "landscape",
        )
        return RenderedImage(
            data=data, content_type="image/jpeg", meta=CallMeta(PROVIDER, "mock-render-v1")
        )


class MockQualityJudge:
    def __init__(self, faults: MockFaults) -> None:
        self.faults = faults

    async def judge(self, preview: RenderedImage, request: RenderRequest) -> QualityVerdict:
        meta = CallMeta(PROVIDER, "mock-judge-v1")
        if request.position in self.faults.reject_quality:
            return QualityVerdict(accepted=False, meta=meta, reasons=["mock_rejected"])
        return QualityVerdict(accepted=True, meta=meta, reasons=["mock_judge_accepts_all"])


class MockInstructionWriter:
    async def write(self, request: InstructionRequest) -> InstructionOutput:
        return InstructionOutput(
            content=compose_instructions(request), meta=CallMeta(PROVIDER, "mock-writer-v1")
        )


def build_mock_providers(faults: MockFaults | None = None) -> AIProviders:
    f = faults or MockFaults()
    return AIProviders(
        name=PROVIDER,
        image_provider=PROVIDER,
        scene=MockSceneAnalyzer(f),
        generator=MockImageGenerator(f),
        judge=MockQualityJudge(f),
        writer=MockInstructionWriter(),
    )
