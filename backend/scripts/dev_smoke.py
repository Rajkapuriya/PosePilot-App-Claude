"""End-to-end smoke test against a running dev server, over real HTTP like the phone.

uv run python scripts/dev_smoke.py [http://127.0.0.1:8000]
Uses generated pictures only (no photos of people). Creates a throwaway account each run.
"""

import io
import re
import sys
import time
import uuid
from typing import Any

import httpx
from PIL import Image, ImageDraw

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
client = httpx.Client(base_url=f"{BASE}/api/v1", timeout=60)


def step(name: str) -> None:
    print(f"  ok  {name}")


def call(method: str, path: str, expect: int, **kwargs: Any) -> Any:
    response = client.request(method, path, **kwargs)
    if response.status_code != expect:
        raise SystemExit(f"FAILED {method} {path}: {response.status_code} {response.text[:300]}")
    return response.json() if response.content else None


def picture() -> bytes:
    img = Image.new("RGB", (900, 1200), (140, 180, 220))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 800, 900, 1200], fill=(200, 180, 130))
    for x in range(0, 900, 30):
        draw.line([x, 0, x, 1200], fill=(40, 40, 40), width=2)
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=90)
    return out.getvalue()


def upload(kind: str) -> str:
    data = picture()
    body = {"kind": kind, "content_type": "image/jpeg", "byte_size": len(data)}
    presigned = call("POST", "/media/upload-url", 201, json=body)
    url = re.sub(r"^http://[^/]+", BASE, presigned["upload_url"])
    stored = httpx.post(
        url, data=presigned["fields"], files={"file": ("u.jpg", data, "image/jpeg")}, timeout=60
    )
    if not stored.is_success:
        raise SystemExit(f"FAILED upload: {stored.status_code}")
    tampered = {**presigned["fields"], "key": presigned["fields"]["key"][:-1] + "0"}
    bad = httpx.post(url, data=tampered, files={"file": ("u.jpg", data, "image/jpeg")})
    if bad.status_code != 403:
        raise SystemExit(f"FAILED: tampered upload was accepted ({bad.status_code})")
    media_id = str(presigned["media_id"])
    call("POST", "/media/confirm-upload", 202, json={"media_id": media_id})
    for _ in range(40):
        media = call("GET", f"/media/{media_id}", 200)
        if media["status"] == "ready":
            return media_id
        if media["status"] == "rejected":
            raise SystemExit(f"FAILED media rejected: {media['rejection_code']}")
        time.sleep(0.5)
    raise SystemExit("FAILED media never became ready")


def main() -> None:
    email = f"smoke-{uuid.uuid4().hex[:8]}@example.com"
    tokens = call(
        "POST",
        "/auth/register",
        201,
        json={"email": email, "password": "correct-horse-42", "confirm_over_18": True},
    )
    client.headers["Authorization"] = f"Bearer {tokens['access_token']}"
    step("register")

    mailbox = httpx.get(f"{BASE}/dev-mailbox").text
    match = re.search(r"verify-email\?token=([A-Za-z0-9_-]+)", mailbox)
    if not match:
        raise SystemExit("FAILED: no verification email in the mailbox")
    call("POST", "/auth/verify-email", 200, json={"token": match.group(1)})
    step("verify email via dev mailbox")

    consents = call("GET", "/users/me/consents", 200)["consents"]
    wanted = {"terms_of_service", "privacy_policy", "image_processing", "ai_generation"}
    changes = [
        {
            "purpose": c["purpose"],
            "granted": True,
            "document_version_id": (c["current_document"] or {}).get("id"),
        }
        for c in consents
        if c["purpose"] in wanted
    ]
    call("POST", "/users/me/consents", 200, json={"changes": changes})
    credits = call("GET", "/billing/credits", 200)
    if credits["available"] != 4:
        raise SystemExit(f"FAILED credits: {credits}")
    step("consent + 4 free credits")

    profile = call(
        "POST", "/reference-profiles", 201, json={"label": "Me", "confirm_authorized": True}
    )
    call(
        "POST",
        f"/reference-profiles/{profile['id']}/images",
        201,
        json={"media_id": upload("reference"), "role": "selfie"},
    )
    step("signed upload, validation, tampered upload refused")

    dest = call("POST", "/destinations", 201, json={"media_id": upload("destination")})
    call("POST", f"/destinations/{dest['id']}/analyze", 202)
    for _ in range(60):
        dest = call("GET", f"/destinations/{dest['id']}", 200)
        if dest["analysis_status"] in ("ready", "failed"):
            break
        time.sleep(0.5)
    if dest["analysis_status"] != "ready":
        raise SystemExit(f"FAILED analysis: {dest['analysis_error']}")
    step(f"scene analysis by {dest['analysis_provider']}")

    shoot = call(
        "POST",
        "/photoshoots",
        201,
        json={"destination_id": dest["id"], "reference_profile_ids": [profile["id"]]},
    )
    job = call(
        "POST",
        f"/photoshoots/{shoot['id']}/generate",
        202,
        headers={"Idempotency-Key": f"smoke-{uuid.uuid4().hex}"},
    )
    for _ in range(240):
        job = call("GET", f"/generation-jobs/{job['id']}", 200)
        if job["status"] in ("completed", "failed", "cancelled"):
            break
        time.sleep(0.5)
    if job["status"] != "completed" or job["delivered_count"] != 4:
        raise SystemExit(f"FAILED job: {job['status']} {job['error_code']}")
    step(f"generated 4 previews (mock images: {job['is_mock']})")

    pose = call("GET", f"/poses/{job['poses'][0]['id']}", 200)
    url = re.sub(r"^http://[^/]+", BASE, pose["preview"]["url"])
    image = httpx.get(url)
    if not image.is_success or image.content[:2] != b"\xff\xd8":
        raise SystemExit("FAILED preview download")
    if httpx.get(url[:-1] + ("0" if url[-1] != "0" else "1")).status_code != 403:
        raise SystemExit("FAILED: tampered download URL was accepted")
    step("signed download; tampered URL refused")
    step(f"instructions: {pose['instructions']['title']!r} ({pose['instructions']['locale']})")
    print("\nAll steps passed.")


if __name__ == "__main__":
    main()
