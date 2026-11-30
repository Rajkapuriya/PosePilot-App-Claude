"""Reference profiles, destinations + scene analysis, pose library and captures."""

from httpx import AsyncClient

from app.core.container import Container
from app.data.pose_templates import TEMPLATES
from app.models.pose import Posture
from app.providers.ai.mock import MockFaults
from app.services.pose_library import plan_poses
from tests.conftest import API, bearer
from tests.studio_helpers import drain, generate, ready_photoshoot, studio_member, upload


async def test_reference_profile_lifecycle_and_limits(
    client: AsyncClient, container: Container
) -> None:
    token = await studio_member(client, container)
    h = bearer(token)
    resp = await client.post(
        f"{API}/reference-profiles", json={"label": "Me", "confirm_authorized": False}, headers=h
    )
    assert resp.status_code == 422
    resp = await client.post(
        f"{API}/reference-profiles",
        json={"label": "Friend", "relationship": "authorized_other", "confirm_authorized": True},
        headers=h,
    )
    assert resp.status_code == 403 and resp.json()["code"] == "FEATURE_DISABLED"
    profile = (
        await client.post(
            f"{API}/reference-profiles", json={"label": "Me", "confirm_authorized": True}, headers=h
        )
    ).json()
    for _ in range(6):
        media_id = await upload(client, container, token, "reference", process=False)
        resp = await client.post(
            f"{API}/reference-profiles/{profile['id']}/images",
            json={"media_id": media_id},
            headers=h,
        )
        assert resp.status_code == 201, resp.text
    extra = await upload(client, container, token, "reference", process=False)
    resp = await client.post(
        f"{API}/reference-profiles/{profile['id']}/images", json={"media_id": extra}, headers=h
    )
    assert resp.status_code == 409 and resp.json()["code"] == "REFERENCE_LIMIT"

    # Destination-kind media can't be used as a reference photo.
    dest_media = await upload(client, container, token, "destination", process=False)
    resp = await client.post(
        f"{API}/reference-profiles/{profile['id']}/images", json={"media_id": dest_media}, headers=h
    )
    assert resp.status_code == 404

    body = (await client.get(f"{API}/reference-profiles/{profile['id']}", headers=h)).json()
    assert len(body["images"]) == 6 and body["ready_image_count"] == 0
    image_id = body["images"][0]["id"]
    media_id = body["images"][0]["image"]["media_id"]
    resp = await client.delete(
        f"{API}/reference-profiles/{profile['id']}/images/{image_id}", headers=h
    )
    assert resp.status_code == 204
    assert (await client.get(f"{API}/media/{media_id}", headers=h)).status_code == 404

    eve = await studio_member(client, container, "eve@example.com")
    assert (
        await client.get(f"{API}/reference-profiles/{profile['id']}", headers=bearer(eve))
    ).status_code == 404
    assert (
        await client.delete(f"{API}/reference-profiles/{profile['id']}", headers=bearer(eve))
    ).status_code == 404
    assert (
        await client.delete(f"{API}/reference-profiles/{profile['id']}", headers=h)
    ).status_code == 204
    assert (await client.get(f"{API}/reference-profiles", headers=h)).json() == []


async def test_destination_scene_analysis_is_mock_labelled(
    client: AsyncClient, container: Container
) -> None:
    token = await studio_member(client, container)
    h = bearer(token)
    media_id = await upload(client, container, token, "destination")
    dest = (
        await client.post(
            f"{API}/destinations", json={"media_id": media_id, "name": "Pier"}, headers=h
        )
    ).json()
    assert dest["analysis_status"] == "none" and dest["image"]["url"]
    dup = await client.post(f"{API}/destinations", json={"media_id": media_id}, headers=h)
    assert dup.status_code == 409
    resp = await client.post(f"{API}/destinations/{dest['id']}/analyze", headers=h)
    assert resp.json()["analysis_status"] == "pending"
    await drain(container)
    dest = (await client.get(f"{API}/destinations/{dest['id']}", headers=h)).json()
    assert dest["analysis_status"] == "ready"
    assert dest["analysis_provider"] == "mock"
    assert dest["analysis"]["summary"].startswith("Mock analysis (not AI)")
    page = (await client.get(f"{API}/destinations", headers=h)).json()
    assert [d["id"] for d in page["items"]] == [dest["id"]]
    eve = await studio_member(client, container, "eve@example.com")
    assert (
        await client.get(f"{API}/destinations/{dest['id']}", headers=bearer(eve))
    ).status_code == 404


async def test_scene_analysis_failure_can_be_retried(
    client: AsyncClient, container: Container, ai_faults: MockFaults
) -> None:
    token = await studio_member(client, container)
    h = bearer(token)
    media_id = await upload(client, container, token, "destination")
    dest = (await client.post(f"{API}/destinations", json={"media_id": media_id}, headers=h)).json()
    ai_faults.scene_error = True
    await client.post(f"{API}/destinations/{dest['id']}/analyze", headers=h)
    await drain(container)
    failed = (await client.get(f"{API}/destinations/{dest['id']}", headers=h)).json()
    assert failed["analysis_status"] == "failed"
    ai_faults.scene_error = False
    await client.post(f"{API}/destinations/{dest['id']}/analyze", headers=h)
    await drain(container)
    assert (await client.get(f"{API}/destinations/{dest['id']}", headers=h)).json()[
        "analysis_status"
    ] == "ready"


async def test_pose_library_filters_and_favorites(
    client: AsyncClient, container: Container
) -> None:
    token = await studio_member(client, container)
    h = bearer(token)
    all_poses = (await client.get(f"{API}/pose-templates", headers=h)).json()
    assert len(all_poses) == len(TEMPLATES) >= 40
    seated = (await client.get(f"{API}/pose-templates?posture=seated", headers=h)).json()
    assert len(seated) >= 10 and {p["posture"] for p in seated} == {"seated"}
    wheelchair = (
        await client.get(f"{API}/pose-templates?accessibility=wheelchair_friendly", headers=h)
    ).json()
    assert wheelchair and all("wheelchair_friendly" in p["accessibility_tags"] for p in wheelchair)
    couples = (await client.get(f"{API}/pose-templates?participants=2", headers=h)).json()
    assert couples and all(p["participants_max"] >= 2 for p in couples)
    easy = (await client.get(f"{API}/pose-templates?max_difficulty=easy", headers=h)).json()
    assert {p["difficulty"] for p in easy} == {"easy"}
    search = (await client.get(f"{API}/pose-templates?q=bench", headers=h)).json()
    assert search and all("bench" in (p["title"] + p["description"]).lower() for p in search)

    pose_id = seated[0]["id"]
    detail = (await client.get(f"{API}/pose-templates/{pose_id}", headers=h)).json()
    assert detail["asset_licence"] == "posepilot-original"
    assert len(detail["target_keypoints"]["people"][0]) == 17
    assert (
        await client.post(f"{API}/pose-templates/{pose_id}/favorite", headers=h)
    ).status_code == 204
    assert (
        await client.post(f"{API}/pose-templates/{pose_id}/favorite", headers=h)
    ).status_code == 204
    favs = (await client.get(f"{API}/pose-templates?favorites=true", headers=h)).json()
    assert [p["id"] for p in favs] == [pose_id] and favs[0]["is_favorite"]
    await client.delete(f"{API}/pose-templates/{pose_id}/favorite", headers=h)
    assert (await client.get(f"{API}/pose-templates?favorites=true", headers=h)).json() == []
    styles = (await client.get(f"{API}/styles", headers=h)).json()
    assert {"slug": "casual", "i18n_key": "styles.casual"} in styles


def test_template_figures_keep_their_authored_proportions() -> None:
    import math

    for t in TEMPLATES:
        aspect = 4 / 3 if t.orientation == "landscape" else 3 / 4
        stored = t.as_row(0)["target_keypoints"]["people"]
        assert all(0 <= v <= 1 for person in stored for point in person for v in point), t.slug
        for authored, fitted in zip(t.people, stored, strict=True):
            for a, b in ((5, 7), (7, 9), (11, 13), (13, 15), (5, 6)):  # limb directions
                want = math.atan2(authored[b][0] - authored[a][0], authored[b][1] - authored[a][1])
                got = math.atan2(
                    (fitted[b][0] - fitted[a][0]) * aspect, fitted[b][1] - fitted[a][1]
                )
                diff = abs((want - got + math.pi) % (2 * math.pi) - math.pi)
                assert math.degrees(diff) < 1.0, (t.slug, a, b)


def test_bundled_offline_pose_pack_is_up_to_date() -> None:
    import json
    from pathlib import Path

    from app.cli import offline_pose_pack

    repo = Path(__file__).resolve().parents[2]
    pack = json.loads(
        (repo / "apps/mobile/src/features/camera/offlinePoses.json").read_text(encoding="utf-8")
    )
    assert pack == json.loads(json.dumps(offline_pose_pack())), "run: app.cli export-poses"


def test_planner_respects_accessibility_and_hazards() -> None:
    from types import SimpleNamespace
    from typing import Any, cast

    from app.models.pose import Difficulty, Orientation, PoseTemplate
    from app.schemas.ai import SceneAnalysisResult

    templates = [PoseTemplate(**t.as_row(i)) for i, t in enumerate(TEMPLATES)]
    for t in templates:  # enum columns are plain strings before a DB round-trip
        t.posture = Posture(t.posture)
        t.difficulty = Difficulty(t.difficulty)
        t.orientation = Orientation(t.orientation)
    session = cast(
        Any,
        SimpleNamespace(
            participants=1,
            max_difficulty=Difficulty.HARD,
            posture=None,
            category=None,
            accessibility_tags=["wheelchair_friendly"],
            style="calm",
            orientation=Orientation.PORTRAIT,
        ),
    )
    chosen = plan_poses(templates, session, None, 6, "seed")
    assert len(chosen) == 6
    assert all("wheelchair_friendly" in t.accessibility_tags for t in chosen)

    scene = SceneAnalysisResult.model_validate(
        {
            "environment": "beach",
            "lighting": {"quality": "soft", "direction": "front", "time_of_day": "day"},
            "subject_zones": [],
            "hazards": ["water_edge", "slippery"],
            "distractions": [],
            "suggested_styles": [],
            "suggested_orientation": "portrait",
            "summary": "Beach",
        }
    )
    session.accessibility_tags = []
    chosen = plan_poses(templates, session, scene, 40, "seed")
    assert chosen and not any({"jump", "dynamic"} & set(t.safety_tags) for t in chosen)
    assert plan_poses(templates, session, scene, 4, "a") == plan_poses(
        templates, session, scene, 4, "a"
    )


async def test_capture_and_compare_with_feedback(client: AsyncClient, container: Container) -> None:
    token = await studio_member(client, container)
    h = bearer(token)
    shoot = await ready_photoshoot(client, container, token, requested_count=1)
    job = (await generate(client, token, shoot["id"])).json()
    await drain(container)
    pose = (await client.get(f"{API}/generation-jobs/{job['id']}", headers=h)).json()["poses"][0]

    media_id = await upload(client, container, token, "capture")
    alignment = {"score": 91, "state": "hold", "visible_joints": 17, "mode": "tripod"}
    resp = await client.post(
        f"{API}/captures",
        json={
            "media_id": media_id,
            "generated_pose_id": pose["id"],
            "capture_mode": "auto",
            "alignment": alignment,
        },
        headers=h,
    )
    assert resp.status_code == 201, resp.text
    capture = resp.json()
    assert capture["photo"]["url"] and capture["compare_preview"]["url"]
    assert capture["compare_title"] == pose["title"]
    assert capture["compare_is_mock"] is True
    assert capture["alignment"] == alignment and capture["capture_mode"] == "auto"
    bad = await client.post(
        f"{API}/captures",
        json={"media_id": media_id, "alignment": {**alignment, "gps": "19.07,72.87"}},
        headers=h,
    )
    assert bad.status_code == 422  # unknown fields (e.g. location) are refused
    again = await client.post(
        f"{API}/captures", json={"media_id": media_id, "generated_pose_id": pose["id"]}, headers=h
    )
    assert again.json()["id"] == capture["id"]  # idempotent on media

    resp = await client.post(
        f"{API}/captures/{capture['id']}/feedback", json={"rating": 6}, headers=h
    )
    assert resp.status_code == 422
    resp = await client.post(
        f"{API}/captures/{capture['id']}/feedback", json={"rating": 4, "success": True}, headers=h
    )
    assert resp.json()["user_rating"] == 4 and resp.json()["success"] is True

    eve = await studio_member(client, container, "eve@example.com")
    assert (
        await client.get(f"{API}/captures/{capture['id']}", headers=bearer(eve))
    ).status_code == 404
    eve_media = await upload(client, container, eve, "capture")
    resp = await client.post(
        f"{API}/captures",
        json={"media_id": eve_media, "generated_pose_id": pose["id"]},
        headers=bearer(eve),
    )
    assert resp.status_code == 404  # can't link to someone else's pose

    assert (await client.get(f"{API}/captures", headers=h)).json()["items"][0]["id"] == capture[
        "id"
    ]
    assert (await client.delete(f"{API}/captures/{capture['id']}", headers=h)).status_code == 204
    assert (await client.get(f"{API}/media/{media_id}", headers=h)).status_code == 404


async def test_deleting_photoshoot_erases_previews(
    client: AsyncClient, container: Container
) -> None:
    token = await studio_member(client, container)
    h = bearer(token)
    shoot = await ready_photoshoot(client, container, token, requested_count=1)
    job = (await generate(client, token, shoot["id"])).json()
    await drain(container)
    pose = (await client.get(f"{API}/generation-jobs/{job['id']}", headers=h)).json()["poses"][0]
    media_id = pose["preview"]["media_id"]
    assert (await client.delete(f"{API}/photoshoots/{shoot['id']}", headers=h)).status_code == 204
    assert (await client.get(f"{API}/media/{media_id}", headers=h)).status_code == 404
    assert (await client.get(f"{API}/poses/{pose['id']}", headers=h)).status_code == 404
    # Financial history survives content deletion.
    txns = (await client.get(f"{API}/billing/transactions", headers=h)).json()["items"]
    assert [t["entry_type"] for t in txns] == ["settle", "reserve", "grant"]
