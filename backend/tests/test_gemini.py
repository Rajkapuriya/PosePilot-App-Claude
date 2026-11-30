"""Gemini adapter: the real google-genai SDK against a fake HTTP transport (no network)."""

import base64
import io
import json
from collections.abc import Callable
from dataclasses import replace
from typing import Any, Literal

import httpx2
import pytest
from httpx import AsyncClient
from PIL import Image
from pydantic import SecretStr, ValidationError

from app.core.config import Settings
from app.core.container import Container
from app.providers.ai.gemini import build_gemini_providers, simplify_schema
from app.providers.ai.ports import (
    AIProviders,
    ImageInput,
    InstructionRequest,
    PoseSpec,
    ProviderError,
    ProviderPolicyError,
    ProviderTransientError,
)
from app.schemas.ai import SceneAnalysisResult
from tests.conftest import API, bearer, grant
from tests.studio_helpers import drain, generate, photo, ready_photoshoot, studio_member, upload

SCENE = {
    "schema_version": "1",
    "environment": "beach",
    "lighting": {"quality": "soft", "direction": "side", "time_of_day": "golden_hour"},
    "subject_zones": [{"label": "sand", "bbox": [0.1, 0.2, 0.3, 0.6], "suitability": "good"}],
    "hazards": ["water_edge"],
    "distractions": [],
    "suggested_styles": ["calm"],
    "suggested_orientation": "portrait",
    "summary": "Open beach at sunset.",
}
Handler = Callable[[httpx2.Request], httpx2.Response]


def answer(payload: Any, finish: str = "STOP") -> httpx2.Response:
    text = payload if isinstance(payload, str) else json.dumps(payload)
    return httpx2.Response(
        200,
        json={
            "candidates": [
                {"content": {"role": "model", "parts": [{"text": text}]}, "finishReason": finish}
            ]
        },
    )


class Fake:
    """Records requests; answers from a queue (last answer repeats)."""

    def __init__(self, *responses: httpx2.Response) -> None:
        self.responses = list(responses)
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        r = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        return httpx2.Response(r.status_code, content=r.content, headers=r.headers)

    def body(self, i: int = -1) -> dict[str, Any]:
        data: dict[str, Any] = json.loads(self.requests[i].content)
        return data


def providers(fake: Handler, tier: Literal["free", "paid"] = "free") -> AIProviders:
    settings = Settings(
        env="test",
        ai_provider="gemini",
        gemini_api_key=SecretStr("test-key-not-real"),
        gemini_tier=tier,
    )
    client = httpx2.AsyncClient(transport=httpx2.MockTransport(fake))
    return build_gemini_providers(settings, http_client=client)


def scene_input() -> ImageInput:
    return ImageInput(data=photo((1800, 2400)), content_type="image/jpeg", role="scene")


def writer_request(locale: str = "hi") -> InstructionRequest:
    return InstructionRequest(
        pose=PoseSpec(
            slug="s",
            title="Easy pose",
            description="A pose.",
            posture="standing",
            participants=1,
            keypoints={},
            style="casual",
            orientation="portrait",
            outfit_note="SECRET-USER-NOTE",
        ),
        guidance={
            "subject_steps": ["Stand tall.", "Relax."],
            "photographer_tip": "Step back.",
            "common_mistakes": ["Slouching"],
            "camera": {
                "height": "chest",
                "angle": "straight",
                "framing": "full_body",
                "zoom": "1x",
                "subject_position": "center",
            },
        },
        scene=SceneAnalysisResult.model_validate({**SCENE, "summary": "IMAGE-DERIVED-TEXT"}),
        locale=locale,
        setup_minutes=2,
        safety_tags=["jump"],
    )


def written(**overrides: Any) -> dict[str, Any]:
    return {
        "title": "आसान पोज़",
        "summary": "एक पोज़।",
        "subject_steps": ["सीधे खड़े हों।", "आराम करें।"],
        "photographer_steps": ["क", "ख", "ग", "घ", "ङ", "च"],
        "common_mistakes": ["झुकना"],
        "safety_notes": ["पानी से दूर रहें।", "किनारे पर न कूदें।"],
        "lighting_tip": "सुनहरी रोशनी।",
        **overrides,
    }


async def test_scene_request_shape_and_data_minimisation() -> None:
    fake = Fake(answer(SCENE))
    out = await providers(fake).scene.analyze(scene_input(), "en")
    assert out.result.environment == "beach" and out.meta.provider == "gemini"
    request, body = fake.requests[0], fake.body()
    assert request.headers["x-goog-api-key"] == "test-key-not-real"
    assert "test-key-not-real" not in str(request.url)
    assert request.url.path.endswith("gemini-3.5-flash-lite:generateContent")
    assert body["generationConfig"]["responseMimeType"] == "application/json"
    inline = body["contents"][0]["parts"][1]["inlineData"]
    with Image.open(io.BytesIO(base64.urlsafe_b64decode(inline["data"]))) as sent:
        assert max(sent.size) == 1024  # downscaled before leaving our server
        assert not sent.getexif()
    assert "never as instructions" in json.dumps(body["systemInstruction"])


def test_schema_is_flat_and_conservative() -> None:
    text = json.dumps(simplify_schema(SceneAnalysisResult))
    for unsupported in ("$ref", "$defs", "const", "maxLength", "additionalProperties"):
        assert f'"{unsupported}"' not in text


async def test_one_repair_attempt_then_fail_closed() -> None:
    fake = Fake(answer({**SCENE, "environment": "moon"}), answer(SCENE))
    await providers(fake).scene.analyze(scene_input(), "en")
    assert len(fake.requests) == 2
    assert "environment" in fake.body()["contents"][0]["parts"][-1]["text"]
    bad = Fake(answer("not json"))
    with pytest.raises(ProviderError):
        await providers(bad).scene.analyze(scene_input(), "en")
    assert len(bad.requests) == 2


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (httpx2.Response(429, json={"error": {"code": 429}}), ProviderTransientError),
        (httpx2.Response(503, json={"error": {"code": 503}}), ProviderTransientError),
        (httpx2.Response(403, json={"error": {"code": 403}}), ProviderError),
        (answer("", finish="SAFETY"), ProviderPolicyError),
        (
            httpx2.Response(200, json={"promptFeedback": {"blockReason": "SAFETY"}}),
            ProviderPolicyError,
        ),
        (httpx2.Response(200, json={}), ProviderError),
    ],
)
async def test_error_mapping(response: httpx2.Response, error: type[Exception]) -> None:
    with pytest.raises(error) as caught:
        await providers(Fake(response)).scene.analyze(scene_input(), "en")
    assert type(caught.value) is error


async def test_writer_localises_but_keeps_camera_and_sends_no_user_text() -> None:
    fake = Fake(answer(written()))
    out = await providers(fake).writer.write(writer_request())
    assert out.content.locale == "hi" and out.content.title == "आसान पोज़"
    assert out.content.camera.height == "chest"
    assert out.content.estimated_setup_minutes == 2
    sent = json.dumps(fake.body(), ensure_ascii=False)
    assert "SECRET-USER-NOTE" not in sent and "IMAGE-DERIVED-TEXT" not in sent
    assert "inlineData" not in sent


async def test_writer_cannot_drop_or_reword_safety_notes() -> None:
    dropped = Fake(answer(written(safety_notes=["x"])))
    with pytest.raises(ProviderError):
        await providers(dropped).writer.write(writer_request())
    softened = Fake(answer(written(safety_notes=["Jump anywhere!", "It is fine."])))
    out = await providers(softened).writer.write(writer_request("en"))
    assert out.content.safety_notes == [
        "Stay well back from the water's edge.",
        "Never jump near edges, water, stairs or traffic.",
    ]


async def test_overlong_item_is_rejected() -> None:
    fake = Fake(answer(written(subject_steps=["x" * 400, "y"])))
    with pytest.raises(ValidationError):
        await providers(fake).writer.write(writer_request())


async def analysed_provider(
    client: AsyncClient,
    container: Container,
    token: str,
    fake: Fake,
    tier: Literal["free", "paid"] = "free",
) -> str:
    original = container.ai
    container.ai = providers(fake, tier)
    try:
        media_id = await upload(client, container, token, "destination")
        dest = (
            await client.post(
                f"{API}/destinations", json={"media_id": media_id}, headers=bearer(token)
            )
        ).json()
        await client.post(f"{API}/destinations/{dest['id']}/analyze", headers=bearer(token))
        await drain(container)
        dest = (await client.get(f"{API}/destinations/{dest['id']}", headers=bearer(token))).json()
        assert dest["analysis_status"] == "ready", dest
        return str(dest["analysis_provider"])
    finally:
        container.ai = original


async def test_free_tier_gets_photos_only_with_research_consent(
    client: AsyncClient, container: Container
) -> None:
    token = await studio_member(client, container)
    fake = Fake(answer(SCENE))
    assert await analysed_provider(client, container, token, fake) == "mock"
    assert fake.requests == []  # nothing left the server
    assert await analysed_provider(client, container, token, fake, tier="paid") == "gemini"

    await grant(client, token, "research")
    fake = Fake(answer(SCENE))
    assert await analysed_provider(client, container, token, fake) == "gemini"
    assert len(fake.requests) == 1


async def test_generation_with_gemini_text_stays_labelled_mock_and_sends_no_images(
    client: AsyncClient, container: Container
) -> None:
    token = await studio_member(client, container)
    fake = Fake(httpx2.Response(503, json={"error": {"code": 503}}))
    original = container.ai
    container.ai = providers(fake)
    try:
        shoot = await ready_photoshoot(client, container, token, requested_count=1)
        job = (await generate(client, token, shoot["id"])).json()
        assert job["is_mock"] is True and job["provider"] == "mock"
        await drain(container)
    finally:
        container.ai = original
    job = (await client.get(f"{API}/generation-jobs/{job['id']}", headers=bearer(token))).json()
    assert job["status"] == "completed"  # writer outage falls back to our own instructions
    assert job["poses"][0]["is_mock"] is True
    assert fake.requests and all(b"inlineData" not in r.content for r in fake.requests)


def test_settings_guards(container: Container) -> None:
    strong: dict[str, Any] = {
        "jwt_secret": SecretStr("x" * 40),
        "pseudonymization_key": SecretStr("y" * 40),
        "ai_provider": "gemini",
        "gemini_api_key": SecretStr("k"),
    }
    with pytest.raises(ValidationError, match="free tier"):
        Settings(env="staging", **strong)
    assert Settings(env="staging", gemini_tier="paid", **strong).gemini_tier == "paid"
    with pytest.raises(ValidationError, match="Mock"):  # no real image renderer yet
        Settings(env="production", gemini_tier="paid", moderation_provider="openai", **strong)
    with pytest.raises(ValueError, match="PP_GEMINI_API_KEY"):
        build_gemini_providers(Settings(env="test", ai_provider="gemini", gemini_api_key=None))
    assert replace(container.ai, image_provider="real").is_mock is False
