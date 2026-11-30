import hashlib
from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.container import Container
from app.core.ids import utcnow
from app.models.consent import LegalDocType, LegalDocumentVersion
from tests.conftest import API, bearer, grant, register

UPLOAD = {"kind": "reference", "content_type": "image/jpeg", "byte_size": 1000}


async def test_features_blocked_until_required_consents(client: AsyncClient) -> None:
    tokens = await register(client)
    h = bearer(tokens["access_token"])
    resp = await client.post(f"{API}/media/upload-url", json=UPLOAD, headers=h)
    assert resp.status_code == 403 and resp.json()["code"] == "CONSENT_REQUIRED"

    summary = await grant(client, tokens["access_token"], "terms_of_service", "privacy_policy")
    assert summary["account_ready"] is True
    # Image processing is a separate, explicit opt-in.
    resp = await client.post(f"{API}/media/upload-url", json=UPLOAD, headers=h)
    assert resp.status_code == 403 and resp.json()["detail"] == "image_processing"

    await grant(client, tokens["access_token"], "image_processing")
    resp = await client.post(f"{API}/media/upload-url", json=UPLOAD, headers=h)
    assert resp.status_code == 201


async def test_consent_requires_current_document_version(client: AsyncClient) -> None:
    tokens = await register(client)
    resp = await client.post(
        f"{API}/users/me/consents",
        json={
            "changes": [
                {
                    "purpose": "terms_of_service",
                    "granted": True,
                    "document_version_id": "00000000-0000-7000-8000-000000000000",
                }
            ]
        },
        headers=bearer(tokens["access_token"]),
    )
    assert resp.status_code == 409 and resp.json()["code"] == "CONSENT_DOCUMENT_OUTDATED"


async def test_new_material_version_requires_reconsent(
    client: AsyncClient, container: Container
) -> None:
    tokens = await register(client)
    await grant(client, tokens["access_token"], "terms_of_service", "privacy_policy")
    async with container.sessionmaker() as db:
        db.add(
            LegalDocumentVersion(
                doc_type=LegalDocType.TERMS,
                locale="en",
                version="0.2.0-draft",
                title="Terms v2",
                url="https://legal.example.invalid/terms/en/0.2.0",
                content_hash=hashlib.sha256(b"v2").hexdigest(),
                effective_at=utcnow() - timedelta(seconds=1),
                requires_reconsent=True,
            )
        )
        await db.commit()
    h = bearer(tokens["access_token"])
    summary = (await client.get(f"{API}/users/me/consents", headers=h)).json()
    assert summary["account_ready"] is False
    terms = next(c for c in summary["consents"] if c["purpose"] == "terms_of_service")
    assert terms["reconsent_required"] is True
    assert terms["current_document"]["version"] == "0.2.0-draft"
    again = await grant(client, tokens["access_token"], "terms_of_service")
    assert again["account_ready"] is True


async def test_withdrawal_takes_effect_immediately(client: AsyncClient) -> None:
    tokens = await register(client)
    await grant(
        client, tokens["access_token"], "terms_of_service", "privacy_policy", "image_processing"
    )
    h = bearer(tokens["access_token"])
    assert (await client.post(f"{API}/media/upload-url", json=UPLOAD, headers=h)).status_code == 201
    resp = await client.post(
        f"{API}/users/me/consents",
        json={"changes": [{"purpose": "image_processing", "granted": False}]},
        headers=h,
    )
    assert resp.status_code == 200
    assert (await client.post(f"{API}/media/upload-url", json=UPLOAD, headers=h)).status_code == 403


async def test_legal_documents_public_endpoint(client: AsyncClient) -> None:
    resp = await client.get(f"{API}/legal/documents", params={"locale": "hi"})
    assert resp.status_code == 200
    docs = resp.json()
    assert {d["doc_type"] for d in docs} >= {"terms", "privacy"}
    assert all(d["is_draft"] for d in docs)  # drafts until legal review
    assert all(d["locale"] == "en" for d in docs)  # falls back to English


async def test_consent_records_are_append_only(client: AsyncClient, container: Container) -> None:
    tokens = await register(client)
    await grant(client, tokens["access_token"], "terms_of_service")
    async with container.engine.connect() as conn:
        with pytest.raises(DBAPIError, match="append-only"):
            await conn.execute(text("UPDATE consent_records SET granted = false"))
        await conn.rollback()
        with pytest.raises(DBAPIError, match="append-only"):
            await conn.execute(text("DELETE FROM consent_records"))
        await conn.rollback()
        with pytest.raises(DBAPIError, match="append-only"):
            await conn.execute(text("UPDATE audit_logs SET action = 'x'"))
        await conn.rollback()
        # Purge jobs may delete when explicitly flagged within their transaction.
        await conn.execute(text("SET LOCAL posepilot.allow_purge = 'on'"))
        result = await conn.execute(text("DELETE FROM consent_records"))
        assert result.rowcount == 1
        await conn.rollback()
