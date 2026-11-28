import re
from datetime import timedelta

import jwt
from httpx import AsyncClient
from sqlalchemy import select

from app.core.container import Container
from app.core.ids import utcnow
from app.models.audit import AuditLog
from app.models.user import AuthProvider, User
from app.providers.email import InMemoryEmailSender
from app.security.social import SocialIdentity
from tests.conftest import API, PASSWORD, FakeSocialVerifier, bearer, register


def _token_from_email(container: Container) -> str:
    assert isinstance(container.email, InMemoryEmailSender)
    body = container.email.outbox[-1].body_text
    match = re.search(r"token=([A-Za-z0-9_\-]+)", body)
    assert match
    return match.group(1)


async def test_register_and_me(client: AsyncClient, container: Container) -> None:
    tokens = await register(client)
    assert tokens["token_type"] == "Bearer"
    assert tokens["user"]["email"] == "ana@example.com"
    assert tokens["user"]["age_attested"] is True
    assert tokens["user"]["email_verified"] is False
    me = await client.get(f"{API}/users/me", headers=bearer(tokens["access_token"]))
    assert me.status_code == 200
    assert isinstance(container.email, InMemoryEmailSender)
    assert container.email.outbox[-1].template == "verify_email"


async def test_register_duplicate_email_case_insensitive(client: AsyncClient) -> None:
    await register(client, "Ana@Example.com")
    resp = await client.post(
        f"{API}/auth/register",
        json={"email": "ana@example.com", "password": PASSWORD, "confirm_over_18": True},
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "EMAIL_TAKEN"


async def test_register_validation_never_echoes_password(client: AsyncClient) -> None:
    resp = await client.post(
        f"{API}/auth/register",
        json={"email": "x@example.com", "password": "Zq9!", "confirm_over_18": False},
    )
    assert resp.status_code == 422
    body = resp.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert resp.headers["content-type"].startswith("application/problem+json")
    assert "Zq9!" not in resp.text


async def test_login_wrong_password_and_unknown_user_look_identical(client: AsyncClient) -> None:
    await register(client)
    bad = await client.post(
        f"{API}/auth/login", json={"email": "ana@example.com", "password": "wrong-pass-1"}
    )
    unknown = await client.post(
        f"{API}/auth/login", json={"email": "nobody@example.com", "password": "wrong-pass-1"}
    )
    assert bad.status_code == unknown.status_code == 401
    assert bad.json()["code"] == unknown.json()["code"] == "INVALID_CREDENTIALS"


async def test_login_rate_limited_per_account(client: AsyncClient) -> None:
    await register(client)
    statuses = [
        (
            await client.post(
                f"{API}/auth/login", json={"email": "ana@example.com", "password": "nope-nope-1"}
            )
        ).status_code
        for _ in range(11)
    ]
    assert statuses[:10] == [401] * 10
    assert statuses[10] == 429


async def test_refresh_rotation_and_reuse_detection(client: AsyncClient) -> None:
    tokens = await register(client)
    first = tokens["refresh_token"]
    r1 = await client.post(f"{API}/auth/refresh", json={"refresh_token": first})
    assert r1.status_code == 200
    second = r1.json()["refresh_token"]
    assert second != first

    # Replay of the rotated token: session is killed.
    replay = await client.post(f"{API}/auth/refresh", json={"refresh_token": first})
    assert replay.status_code == 401
    assert replay.json()["code"] == "SESSION_REVOKED"
    # ...including the legitimately-rotated token and the access token.
    r2 = await client.post(f"{API}/auth/refresh", json={"refresh_token": second})
    assert r2.status_code == 401
    me = await client.get(f"{API}/users/me", headers=bearer(r1.json()["access_token"]))
    assert me.status_code == 401


async def test_logout_revokes_access_immediately(client: AsyncClient) -> None:
    tokens = await register(client)
    h = bearer(tokens["access_token"])
    assert (await client.post(f"{API}/auth/logout", json={}, headers=h)).status_code == 204
    assert (await client.get(f"{API}/users/me", headers=h)).status_code == 401


async def test_logout_all_and_session_listing(client: AsyncClient) -> None:
    a = await register(client)
    b = await client.post(
        f"{API}/auth/login",
        json={
            "email": "ana@example.com",
            "password": PASSWORD,
            "device": {"device_name": "Pixel", "platform": "android"},
        },
    )
    sessions = await client.get(f"{API}/auth/sessions", headers=bearer(a["access_token"]))
    assert len(sessions.json()) == 2
    assert sum(s["current"] for s in sessions.json()) == 1
    out = await client.post(f"{API}/auth/logout-all", headers=bearer(a["access_token"]))
    assert out.status_code == 200
    for t in (a["access_token"], b.json()["access_token"]):
        assert (await client.get(f"{API}/users/me", headers=bearer(t))).status_code == 401


async def test_cannot_revoke_someone_elses_session(client: AsyncClient) -> None:
    a = await register(client, "a@example.com")
    b = await register(client, "b@example.com")
    b_sessions = await client.get(f"{API}/auth/sessions", headers=bearer(b["access_token"]))
    sid = b_sessions.json()[0]["id"]
    resp = await client.delete(f"{API}/auth/sessions/{sid}", headers=bearer(a["access_token"]))
    assert resp.status_code == 404


async def test_expired_and_tampered_access_tokens(
    client: AsyncClient, container: Container
) -> None:
    tokens = await register(client)
    claims = jwt.decode(tokens["access_token"], options={"verify_signature": False})
    claims["exp"] = int((utcnow() - timedelta(minutes=5)).timestamp())
    secret = container.settings.jwt_secret.get_secret_value()
    expired = jwt.encode(claims, secret, algorithm="HS256")
    resp = await client.get(f"{API}/users/me", headers=bearer(expired))
    assert resp.status_code == 401 and resp.json()["code"] == "TOKEN_EXPIRED"
    forged = jwt.encode({**claims, "exp": 9999999999}, "wrong-secret-wrong-secret-0123456789")
    resp = await client.get(f"{API}/users/me", headers=bearer(forged))
    assert resp.status_code == 401 and resp.json()["code"] == "INVALID_TOKEN"
    admin_aud = jwt.encode({**claims, "exp": 9999999999, "aud": "admin"}, secret)
    assert (await client.get(f"{API}/users/me", headers=bearer(admin_aud))).status_code == 401


async def test_email_verification_single_use(client: AsyncClient, container: Container) -> None:
    tokens = await register(client)
    token = _token_from_email(container)
    ok = await client.post(f"{API}/auth/verify-email", json={"token": token})
    assert ok.status_code == 200
    again = await client.post(f"{API}/auth/verify-email", json={"token": token})
    assert again.status_code == 400
    me = await client.get(f"{API}/users/me", headers=bearer(tokens["access_token"]))
    assert me.json()["email_verified"] is True


async def test_password_reset_flow(client: AsyncClient, container: Container) -> None:
    tokens = await register(client)
    assert isinstance(container.email, InMemoryEmailSender)
    container.email.outbox.clear()
    unknown = await client.post(f"{API}/auth/forgot-password", json={"email": "no@example.com"})
    assert unknown.status_code == 202 and container.email.outbox == []

    resp = await client.post(f"{API}/auth/forgot-password", json={"email": "ana@example.com"})
    assert resp.status_code == 202
    token = _token_from_email(container)
    new_pw = "brand-new-pass-7"
    done = await client.post(
        f"{API}/auth/reset-password", json={"token": token, "new_password": new_pw}
    )
    assert done.status_code == 200
    # Existing sessions revoked; old password rejected; new accepted; token single-use.
    me = await client.get(f"{API}/users/me", headers=bearer(tokens["access_token"]))
    assert me.status_code == 401
    old = await client.post(
        f"{API}/auth/login", json={"email": "ana@example.com", "password": PASSWORD}
    )
    assert old.status_code == 401
    new = await client.post(
        f"{API}/auth/login", json={"email": "ana@example.com", "password": new_pw}
    )
    assert new.status_code == 200
    reuse = await client.post(
        f"{API}/auth/reset-password", json={"token": token, "new_password": "another-pass-9"}
    )
    assert reuse.status_code == 400


async def test_guest_then_upgrade(client: AsyncClient) -> None:
    resp = await client.post(f"{API}/auth/guest", json={"confirm_over_18": True})
    assert resp.status_code == 201
    g = resp.json()
    assert g["user"]["is_guest"] is True and g["user"]["email"] is None
    up = await client.post(
        f"{API}/auth/guest/upgrade",
        json={"email": "guest@example.com", "password": PASSWORD},
        headers=bearer(g["access_token"]),
    )
    assert up.status_code == 200
    assert up.json()["is_guest"] is False
    login = await client.post(
        f"{API}/auth/login", json={"email": "guest@example.com", "password": PASSWORD}
    )
    assert login.status_code == 200


async def test_social_new_user_requires_age_attestation(
    client: AsyncClient, container: Container
) -> None:
    assert isinstance(container.social, FakeSocialVerifier)
    container.social.identities["google-token-new-user-000"] = SocialIdentity(
        AuthProvider.GOOGLE, "g-sub-1", "new@example.com", True
    )
    resp = await client.post(
        f"{API}/auth/social", json={"provider": "google", "id_token": "google-token-new-user-000"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["is_new_user"] is True
    assert data["user"]["age_attested"] is False and data["user"]["email_verified"] is True
    h = bearer(data["access_token"])
    gated = await client.get(f"{API}/media/00000000-0000-7000-8000-000000000000", headers=h)
    assert gated.status_code == 403 and gated.json()["code"] == "AGE_ATTESTATION_REQUIRED"
    att = await client.post(
        f"{API}/users/me/age-attestation", json={"confirm_over_18": True}, headers=h
    )
    assert att.json()["age_attested"] is True
    # Same identity again => same user, not new.
    again = await client.post(
        f"{API}/auth/social", json={"provider": "google", "id_token": "google-token-new-user-000"}
    )
    assert again.json()["is_new_user"] is False
    assert again.json()["user"]["id"] == data["user"]["id"]


async def test_social_takes_over_unverified_squatted_account_safely(
    client: AsyncClient, container: Container
) -> None:
    squatter = await register(client, "victim@example.com")  # unverified password account
    assert isinstance(container.social, FakeSocialVerifier)
    container.social.identities["apple-token-victim-0000"] = SocialIdentity(
        AuthProvider.APPLE, "apple-sub-9", "victim@example.com", True
    )
    resp = await client.post(
        f"{API}/auth/social",
        json={"provider": "apple", "id_token": "apple-token-victim-0000", "nonce": "n"},
    )
    assert resp.status_code == 200
    assert resp.json()["user"]["id"] == squatter["user"]["id"]
    # Squatter's password and sessions no longer work.
    me = await client.get(f"{API}/users/me", headers=bearer(squatter["access_token"]))
    assert me.status_code == 401
    login = await client.post(
        f"{API}/auth/login", json={"email": "victim@example.com", "password": PASSWORD}
    )
    assert login.status_code == 401


async def test_invalid_social_token(client: AsyncClient) -> None:
    resp = await client.post(
        f"{API}/auth/social", json={"provider": "google", "id_token": "x" * 40}
    )
    assert resp.status_code == 401 and resp.json()["code"] == "SOCIAL_TOKEN_INVALID"


async def test_account_deletion_request(client: AsyncClient, container: Container) -> None:
    tokens = await register(client)
    h = bearer(tokens["access_token"])
    wrong = await client.request(
        "DELETE",
        f"{API}/users/me",
        json={"password": "bad-pass-123", "confirm": "DELETE"},
        headers=h,
    )
    assert wrong.status_code == 401
    ok = await client.request(
        "DELETE", f"{API}/users/me", json={"password": PASSWORD, "confirm": "DELETE"}, headers=h
    )
    assert ok.status_code == 202
    assert (await client.get(f"{API}/users/me", headers=h)).status_code == 401
    login = await client.post(
        f"{API}/auth/login", json={"email": "ana@example.com", "password": PASSWORD}
    )
    assert login.status_code == 403 and login.json()["code"] == "ACCOUNT_PENDING_DELETION"
    async with container.sessionmaker() as db:
        user = (await db.execute(select(User))).unique().scalar_one()
        assert user.deletion_requested_at is not None
        actions = (await db.execute(select(AuditLog.action))).scalars().all()
        assert "user.deletion_requested" in actions


async def test_patch_profile(client: AsyncClient) -> None:
    tokens = await register(client)
    h = bearer(tokens["access_token"])
    resp = await client.patch(
        f"{API}/users/me",
        json={
            "display_name": "Ana",
            "locale": "gu",
            "preferred_styles": ["candid", "candid", "travel"],
            "accessibility": {"seated_poses_only": True},
        },
        headers=h,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["locale"] == "gu"
    assert body["profile"]["preferred_styles"] == ["candid", "travel"]
    assert body["profile"]["accessibility"]["seated_poses_only"] is True
    bad = await client.patch(f"{API}/users/me", json={"role": "admin"}, headers=h)
    assert bad.status_code == 422  # mass-assignment blocked (extra=forbid)
