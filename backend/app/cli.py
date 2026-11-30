"""Operational commands. Usage: ``uv run python -m app.cli seed-legal|seed-poses``."""

import argparse
import asyncio
import hashlib
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import create_engine, create_sessionmaker
from app.models.consent import LegalDocType, LegalDocumentVersion

DRAFT_TITLES: dict[LegalDocType, str] = {
    LegalDocType.TERMS: "Terms of Service (DRAFT)",
    LegalDocType.PRIVACY: "Privacy Policy (DRAFT)",
    LegalDocType.IMAGE_CONSENT_NOTICE: "Image and Likeness Consent Notice (DRAFT)",
    LegalDocType.AI_USAGE_POLICY: "AI Usage and Safety Policy (DRAFT)",
}


async def seed_legal_drafts(db: AsyncSession, base_url: str, version: str = "0.1.0-draft") -> int:
    """Insert placeholder *draft* documents so consent flows work in dev/staging.

    These are not legally reviewed; ``is_draft`` stays true until counsel approves a version.
    """
    created = 0
    for doc_type, title in DRAFT_TITLES.items():
        exists = await db.execute(
            select(LegalDocumentVersion.id).where(
                LegalDocumentVersion.doc_type == doc_type,
                LegalDocumentVersion.locale == "en",
                LegalDocumentVersion.version == version,
            )
        )
        if exists.scalar_one_or_none():
            continue
        url = f"{base_url.rstrip('/')}/{doc_type.value}/en/{version}"
        db.add(
            LegalDocumentVersion(
                doc_type=doc_type,
                locale="en",
                version=version,
                title=title,
                url=url,
                content_hash=hashlib.sha256(url.encode()).hexdigest(),
                effective_at=datetime(2026, 1, 1, tzinfo=UTC),
                is_draft=True,
            )
        )
        created += 1
    await db.commit()
    return created


def export_openapi(path: str) -> None:
    """Write the OpenAPI document used to generate typed clients (mobile/admin)."""
    import json
    from pathlib import Path

    from app.core.config import Settings
    from app.main import create_app

    spec = create_app(Settings(env="local")).openapi()
    Path(path).write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def offline_pose_pack() -> dict[str, object]:
    """Poses bundled in the app so guided capture works without a connection."""
    from app.data.pose_templates import LICENCE, template_rows

    keys = [
        "slug",
        "title",
        "description",
        "category",
        "posture",
        "difficulty",
        "orientation",
        "participants_min",
        "participants_max",
        "accessibility_tags",
        "safety_tags",
        "setup_minutes",
        "target_keypoints",
        "guidance",
    ]
    poses = [{k: row[k] for k in keys} for row in template_rows()]
    return {"version": 1, "licence": LICENCE, "poses": poses}


def export_pose_pack(path: str) -> None:
    import json
    from pathlib import Path

    text = json.dumps(offline_pose_pack(), ensure_ascii=False, separators=(",", ":")) + "\n"
    Path(path).write_text(text, encoding="utf-8", newline="\n")


async def check_gemini() -> None:
    """Live check of PP_GEMINI_API_KEY using a generated picture only (no personal data)."""
    import io

    from PIL import Image, ImageDraw

    from app.providers.ai.gemini import build_gemini_providers
    from app.providers.ai.ports import ImageInput, ProviderError

    settings = get_settings()
    ai = build_gemini_providers(settings)
    img = Image.new("RGB", (640, 480), (120, 180, 240))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 300, 640, 480], fill=(225, 200, 150))
    draw.ellipse([480, 40, 560, 120], fill=(255, 220, 80))
    out = io.BytesIO()
    img.save(out, format="JPEG")
    try:
        result = await ai.scene.analyze(ImageInput(out.getvalue(), "image/jpeg", "scene"), "en")
    except ProviderError as exc:
        raise SystemExit(f"Gemini check failed: {type(exc).__name__}: {exc}") from None
    print(  # noqa: T201
        f"OK  model={settings.gemini_model} tier={settings.gemini_tier} "
        f"environment={result.result.environment}\n    {result.result.summary}"
    )


async def _main(cmd: str, base_url: str) -> None:
    settings = get_settings()
    engine = create_engine(settings)
    try:
        async with create_sessionmaker(engine)() as db:
            if cmd == "seed-legal":
                n = await seed_legal_drafts(db, base_url)
                print(f"Seeded {n} draft legal document(s)")  # noqa: T201
            elif cmd == "seed-poses":
                from app.services.pose_library import seed_pose_templates

                n = await seed_pose_templates(db)
                print(f"Upserted {n} original pose template(s)")  # noqa: T201
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=["seed-legal", "seed-poses", "export-openapi", "export-poses", "check-gemini"],
    )
    parser.add_argument("--base-url", default="https://legal.example.invalid")
    parser.add_argument("--out", default="openapi.json")
    args = parser.parse_args()
    if args.command == "export-openapi":
        export_openapi(args.out)
    elif args.command == "export-poses":
        export_pose_pack(args.out)
    elif args.command == "check-gemini":
        asyncio.run(check_gemini())
    else:
        asyncio.run(_main(args.command, args.base_url))
