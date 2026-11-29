"""Generation pipeline: credits reserve/settle/refund under fault injection, cancel, idempotency."""

import uuid
from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text, update
from sqlalchemy.exc import DBAPIError

from app.core.container import Container
from app.core.ids import utcnow
from app.models.credits import CreditBalance, CreditLedgerEntry
from app.models.photoshoot import GenerationJob, JobStatus
from app.models.user import User
from app.providers.ai.mock import MockFaults
from app.providers.tasks import RecordingTaskQueue
from app.schemas.ai import PoseInstructionsContent
from app.services.credit_service import CreditService, find_ledger_drift
from app.services.generation_worker import recover_stuck_jobs
from app.services.photoshoot_service import GENERATE_TASK
from tests.conftest import API, bearer
from tests.studio_helpers import drain, generate, ready_photoshoot, run_job, studio_member


async def credits(client: AsyncClient, token: str) -> dict[str, int]:
    body: dict[str, int] = (
        await client.get(f"{API}/billing/credits", headers=bearer(token))
    ).json()
    return body


async def assert_ledger_consistent(container: Container, email: str = "ana@example.com") -> None:
    async with container.sessionmaker() as db:
        user = (await db.execute(select(User).where(User.email == email))).scalar_one()
        balance = await db.get(CreditBalance, user.id)
        assert balance is not None
        total = await CreditService(db, container.settings).ledger_sum(user.id)
        assert total == balance.available + balance.reserved


async def test_happy_path_delivers_four_previews_and_settles(
    client: AsyncClient, container: Container
) -> None:
    token = await studio_member(client, container)
    assert (await credits(client, token))["available"] == 4  # free grant (verified email)
    shoot = await ready_photoshoot(client, container, token)

    resp = await generate(client, token, shoot["id"])
    assert resp.status_code == 202, resp.text
    job = resp.json()
    assert job["status"] == "queued" and job["requested_count"] == 4
    assert job["is_mock"] is True
    assert await credits(client, token) == {"available": 0, "reserved": 4, "credits_per_preview": 1}

    assert await drain(container) == [JobStatus.COMPLETED]
    job = (await client.get(f"{API}/generation-jobs/{job['id']}", headers=bearer(token))).json()
    assert job["status"] == "completed" and job["stage"] == "done"
    assert job["delivered_count"] == 4
    assert job["credits"] == {"reserved": 4, "settled": 4, "refunded": 0}
    assert all(p["status"] == "delivered" and p["preview"]["url"] for p in job["poses"])
    assert all(p["is_ai_generated"] and p["is_mock"] for p in job["poses"])
    assert len({p["template_id"] for p in job["poses"]}) == 4  # four different poses
    assert await credits(client, token) == {"available": 0, "reserved": 0, "credits_per_preview": 1}

    detail = (
        await client.get(f"{API}/poses/{job['poses'][0]['id']}", headers=bearer(token))
    ).json()
    instructions = PoseInstructionsContent.model_validate(detail["instructions"])
    assert instructions.subject_steps and instructions.photographer_steps
    assert instructions.safety_notes
    assert detail["target_keypoints"]["format"] == "coco17"
    assert detail["target_keypoints"]["source"] == "template"
    await assert_ledger_consistent(container)


async def test_partial_failures_refund_exactly_the_undelivered_poses(
    client: AsyncClient, container: Container, ai_faults: MockFaults
) -> None:
    token = await studio_member(client, container)
    shoot = await ready_photoshoot(client, container, token)
    ai_faults.transient[0] = 1  # recovers on retry
    ai_faults.permanent.add(1)  # provider error
    ai_faults.reject_quality.add(2)  # judge rejects every attempt
    ai_faults.policy.add(3)  # provider safety refusal

    job = (await generate(client, token, shoot["id"])).json()
    await drain(container)
    job = (await client.get(f"{API}/generation-jobs/{job['id']}", headers=bearer(token))).json()
    statuses = {p["position"]: (p["status"], p["error_code"]) for p in job["poses"]}
    assert statuses == {
        0: ("delivered", None),
        1: ("failed", "provider_error"),
        2: ("failed", "quality_rejected"),
        3: ("failed", "policy"),
    }
    assert job["status"] == "completed"
    assert job["credits"] == {"reserved": 4, "settled": 1, "refunded": 3}
    assert await credits(client, token) == {"available": 3, "reserved": 0, "credits_per_preview": 1}
    await assert_ledger_consistent(container)


async def test_total_failure_marks_job_failed_and_refunds_everything(
    client: AsyncClient, container: Container, ai_faults: MockFaults
) -> None:
    token = await studio_member(client, container)
    shoot = await ready_photoshoot(client, container, token, requested_count=2)
    ai_faults.transient.update({0: 5, 1: 5})  # never recovers within max attempts
    job = (await generate(client, token, shoot["id"])).json()
    await drain(container)
    job = (await client.get(f"{API}/generation-jobs/{job['id']}", headers=bearer(token))).json()
    assert job["status"] == "failed" and job["error_code"] == "no_previews_delivered"
    assert {p["error_code"] for p in job["poses"]} == {"provider_unavailable"}
    assert (await credits(client, token))["available"] == 4
    await assert_ledger_consistent(container)


async def test_idempotency_key_prevents_double_charge(
    client: AsyncClient, container: Container
) -> None:
    token = await studio_member(client, container)
    shoot = await ready_photoshoot(client, container, token, requested_count=2)
    first = (await generate(client, token, shoot["id"], "same-key-123")).json()
    again = await generate(client, token, shoot["id"], "same-key-123")
    assert again.status_code == 202 and again.json()["id"] == first["id"]
    assert (await credits(client, token))["reserved"] == 2
    other = await ready_photoshoot(client, container, token, requested_count=1)
    conflict = await generate(client, token, other["id"], "same-key-123")
    assert conflict.status_code == 409 and conflict.json()["code"] == "IDEMPOTENCY_CONFLICT"
    busy = await generate(client, token, other["id"], "another-key-1")
    assert busy.status_code == 409 and busy.json()["code"] == "GENERATION_IN_PROGRESS"
    missing = await client.post(f"{API}/photoshoots/{shoot['id']}/generate", headers=bearer(token))
    assert missing.status_code == 400 and missing.json()["code"] == "IDEMPOTENCY_KEY_REQUIRED"


async def test_cancel_before_start_refunds_all(client: AsyncClient, container: Container) -> None:
    token = await studio_member(client, container)
    shoot = await ready_photoshoot(client, container, token)
    job = (await generate(client, token, shoot["id"])).json()
    resp = await client.post(f"{API}/generation-jobs/{job['id']}/cancel", headers=bearer(token))
    assert resp.json()["status"] == "cancelled"
    assert resp.json()["credits"]["refunded"] == 4
    assert await drain(container) == [None]  # worker skips a cancelled job
    assert (await credits(client, token))["available"] == 4
    await assert_ledger_consistent(container)


async def test_cancel_while_running_stops_remaining_poses(
    client: AsyncClient, container: Container
) -> None:
    token = await studio_member(client, container)
    shoot = await ready_photoshoot(client, container, token)
    job = (await generate(client, token, shoot["id"])).json()
    async with container.sessionmaker() as db:  # simulate: worker started, user then cancels
        await db.execute(
            update(GenerationJob)
            .where(GenerationJob.id == uuid.UUID(job["id"]))
            .values(status=JobStatus.RUNNING, cancel_requested_at=utcnow())
        )
        await db.commit()
    await drain(container)
    job = (await client.get(f"{API}/generation-jobs/{job['id']}", headers=bearer(token))).json()
    assert job["status"] == "cancelled"
    assert {p["status"] for p in job["poses"]} == {"cancelled"}
    assert (await credits(client, token))["available"] == 4


async def test_consent_withdrawn_after_queueing_fails_and_refunds(
    client: AsyncClient, container: Container
) -> None:
    token = await studio_member(client, container)
    shoot = await ready_photoshoot(client, container, token)
    job = (await generate(client, token, shoot["id"])).json()
    summary = (await client.get(f"{API}/users/me/consents", headers=bearer(token))).json()
    doc = next(c for c in summary["consents"] if c["purpose"] == "ai_generation")[
        "current_document"
    ]
    resp = await client.post(
        f"{API}/users/me/consents",
        json={
            "changes": [
                {"purpose": "ai_generation", "granted": False, "document_version_id": doc["id"]}
            ]
        },
        headers=bearer(token),
    )
    assert resp.status_code == 200, resp.text
    await drain(container)
    job = (await client.get(f"{API}/generation-jobs/{job['id']}", headers=bearer(token))).json()
    assert job["status"] == "failed" and job["error_code"] == "consent_withdrawn"
    assert (await credits(client, token))["available"] == 4


async def test_guards_insufficient_credits_disabled_and_consent(
    client: AsyncClient, container: Container
) -> None:
    unverified = await studio_member(client, container, "new@example.com", verified=False)
    shoot = await ready_photoshoot(client, container, unverified, requested_count=1)
    resp = await generate(client, unverified, shoot["id"])
    assert resp.status_code == 402 and resp.json()["code"] == "INSUFFICIENT_CREDITS"
    async with container.sessionmaker() as db:
        jobs = (await db.execute(select(GenerationJob))).scalars().all()
        assert jobs == []

    container.settings.feature_flags["generation.enabled"] = False
    resp = await generate(client, unverified, shoot["id"], "kill-switch-1")
    assert resp.status_code == 503 and resp.json()["code"] == "GENERATION_DISABLED"


async def test_generation_requires_ai_consent_and_scene_analysis(
    client: AsyncClient, container: Container
) -> None:
    from tests.conftest import member
    from tests.studio_helpers import upload

    tokens = await member(client, "plain@example.com")  # image_processing but no ai_generation
    token = tokens["access_token"]
    dest_media = await upload(client, container, token, "destination")
    dest = (
        await client.post(
            f"{API}/destinations", json={"media_id": dest_media}, headers=bearer(token)
        )
    ).json()
    profile = (
        await client.post(
            f"{API}/reference-profiles",
            json={"label": "Me", "confirm_authorized": True},
            headers=bearer(token),
        )
    ).json()
    resp = await client.post(
        f"{API}/photoshoots",
        json={"destination_id": dest["id"], "reference_profile_ids": [profile["id"]]},
        headers=bearer(token),
    )
    assert resp.status_code == 403 and resp.json()["code"] == "CONSENT_REQUIRED"

    token2 = await studio_member(client, container)
    dest_media = await upload(client, container, token2, "destination")
    dest = (
        await client.post(
            f"{API}/destinations", json={"media_id": dest_media}, headers=bearer(token2)
        )
    ).json()
    profile = (
        await client.post(
            f"{API}/reference-profiles",
            json={"label": "Me", "confirm_authorized": True},
            headers=bearer(token2),
        )
    ).json()
    shoot = (
        await client.post(
            f"{API}/photoshoots",
            json={"destination_id": dest["id"], "reference_profile_ids": [profile["id"]]},
            headers=bearer(token2),
        )
    ).json()
    resp = await generate(client, token2, shoot["id"])
    assert resp.status_code == 409 and resp.json()["code"] == "SCENE_ANALYSIS_REQUIRED"


async def test_regenerate_single_pose_and_gallery_favorites(
    client: AsyncClient, container: Container
) -> None:
    token = await studio_member(client, container)
    shoot = await ready_photoshoot(client, container, token, requested_count=2)
    job = (await generate(client, token, shoot["id"])).json()
    await drain(container)
    pose = (await client.get(f"{API}/generation-jobs/{job['id']}", headers=bearer(token))).json()[
        "poses"
    ][0]
    resp = await client.post(
        f"{API}/poses/{pose['id']}/regenerate",
        headers={**bearer(token), "Idempotency-Key": "regen-key-01"},
    )
    assert resp.status_code == 202, resp.text
    regen = resp.json()
    assert regen["requested_count"] == 1
    await drain(container)
    regen = (await client.get(f"{API}/generation-jobs/{regen['id']}", headers=bearer(token))).json()
    assert regen["poses"][0]["template_id"] == pose["template_id"]

    assert (
        await client.post(f"{API}/poses/{pose['id']}/favorite", headers=bearer(token))
    ).status_code == 204
    gallery = (await client.get(f"{API}/poses", headers=bearer(token))).json()
    assert len(gallery["items"]) == 3
    favs = (await client.get(f"{API}/poses?favorites=true", headers=bearer(token))).json()
    assert [p["id"] for p in favs["items"]] == [pose["id"]] and favs["items"][0]["is_favorite"]
    page1 = (await client.get(f"{API}/poses?limit=2", headers=bearer(token))).json()
    page2 = (
        await client.get(
            f"{API}/poses?limit=2&cursor={page1['next_cursor']}", headers=bearer(token)
        )
    ).json()
    assert len(page1["items"]) == 2 and len(page2["items"]) == 1 and page2["next_cursor"] is None


async def test_other_users_cannot_see_or_cancel_jobs(
    client: AsyncClient, container: Container
) -> None:
    token = await studio_member(client, container)
    shoot = await ready_photoshoot(client, container, token, requested_count=1)
    job = (await generate(client, token, shoot["id"])).json()
    await drain(container)
    pose_id = (
        await client.get(f"{API}/generation-jobs/{job['id']}", headers=bearer(token))
    ).json()["poses"][0]["id"]
    eve = await studio_member(client, container, "eve@example.com")
    for method, path in [
        ("GET", f"/generation-jobs/{job['id']}"),
        ("POST", f"/generation-jobs/{job['id']}/cancel"),
        ("GET", f"/photoshoots/{shoot['id']}"),
        ("DELETE", f"/photoshoots/{shoot['id']}"),
        ("GET", f"/poses/{pose_id}"),
        ("POST", f"/poses/{pose_id}/favorite"),
    ]:
        resp = await client.request(method, f"{API}{path}", headers=bearer(eve))
        assert resp.status_code == 404, (method, path, resp.status_code)
    resp = await generate(client, eve, shoot["id"], "eve-key-0001")
    assert resp.status_code == 404


async def test_ledger_is_append_only(client: AsyncClient, container: Container) -> None:
    token = await studio_member(client, container)
    await credits(client, token)
    async with container.sessionmaker() as db:
        with pytest.raises(DBAPIError):
            await db.execute(text("UPDATE credit_ledger SET available_delta = 1000"))
        await db.rollback()
        with pytest.raises(DBAPIError):
            await db.execute(text("DELETE FROM credit_ledger"))
        await db.rollback()
        assert len((await db.execute(select(CreditLedgerEntry))).scalars().all()) == 1


async def test_stuck_jobs_are_requeued_and_resume(
    client: AsyncClient, container: Container
) -> None:
    token = await studio_member(client, container)
    shoot = await ready_photoshoot(client, container, token, requested_count=2)
    job = (await generate(client, token, shoot["id"])).json()
    assert isinstance(container.tasks, RecordingTaskQueue)
    container.tasks.tasks.clear()  # the original message was lost
    stale = utcnow() - timedelta(seconds=container.settings.generation_stale_after_seconds + 60)
    async with container.sessionmaker() as db:
        await db.execute(
            update(GenerationJob)
            .where(GenerationJob.id == uuid.UUID(job["id"]))
            .values(status=JobStatus.RUNNING, heartbeat_at=stale)
        )
        await db.commit()
        assert await recover_stuck_jobs(db, container.settings, container.tasks) == 1
    assert container.tasks.tasks == [(GENERATE_TASK, {"job_id": job["id"]})]
    await drain(container)
    # A duplicate delivery of the task after completion is a no-op (no double settlement).
    assert await run_job(container, job["id"]) is None
    job = (await client.get(f"{API}/generation-jobs/{job['id']}", headers=bearer(token))).json()
    assert job["status"] == "completed" and job["delivered_count"] == 2
    await assert_ledger_consistent(container)


async def test_reconciliation_detects_balance_drift(
    client: AsyncClient, container: Container
) -> None:
    token = await studio_member(client, container)
    await credits(client, token)
    async with container.sessionmaker() as db:
        assert await find_ledger_drift(db) == []
        await db.execute(update(CreditBalance).values(available=CreditBalance.available + 5))
        await db.commit()
        drift = await find_ledger_drift(db)
    assert [(balance, ledger) for _, balance, ledger in drift] == [(9, 4)]
