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
    parser.add_argument("command", choices=["seed-legal", "seed-poses", "export-openapi"])
    parser.add_argument("--base-url", default="https://legal.example.invalid")
    parser.add_argument("--out", default="openapi.json")
    args = parser.parse_args()
    if args.command == "export-openapi":
        export_openapi(args.out)
    else:
        asyncio.run(_main(args.command, args.base_url))
