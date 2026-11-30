import hashlib
import io
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from PIL import Image
from pydantic import SecretStr, ValidationError

from app.core.config import Settings
from app.core.errors import AppError
from app.core.ids import uuid7
from app.core.logging import REDACTED, redact_processor
from app.models.user import AuthProvider
from app.security.passwords import hash_password, verify_password
from app.security.social import APPLE_ISSUER, GOOGLE_ISSUERS, validate_claims
from app.utils.images import sniff_image_type


def test_uuid7_version_and_ordering() -> None:
    ids = [uuid7() for _ in range(50)]
    assert all(u.version == 7 for u in ids)
    assert all(u.variant == "specified in RFC 4122" for u in ids)
    assert [u.int >> 80 for u in ids] == sorted(u.int >> 80 for u in ids)


def test_password_hashing() -> None:
    h = hash_password("a-good-password-1")
    assert h.startswith("$argon2id$")
    assert verify_password(h, "a-good-password-1") == (True, False)
    assert verify_password(h, "wrong") == (False, False)
    assert verify_password(None, "anything") == (False, False)


def test_log_redaction() -> None:
    event = {
        "event": "x",
        "password": "p",
        "payload": {"refresh_token": "t", "ok": 1, "nested": [{"Authorization": "b"}]},
    }
    out = redact_processor(None, "info", event)
    assert out["password"] == REDACTED
    assert out["payload"]["refresh_token"] == REDACTED
    assert out["payload"]["ok"] == 1
    assert out["payload"]["nested"][0]["Authorization"] == REDACTED


def _img(fmt: str) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (10, 10)).save(buf, format=fmt)
    return buf.getvalue()


def test_sniff_image_type() -> None:
    assert sniff_image_type(_img("JPEG")) == "image/jpeg"
    assert sniff_image_type(_img("PNG")) == "image/png"
    assert sniff_image_type(_img("WEBP")) == "image/webp"
    assert sniff_image_type(b"\x00\x00\x00\x18ftypheic" + b"\x00" * 8) == "image/heic"
    assert sniff_image_type(b"GIF89a....") is None
    assert sniff_image_type(b"") is None


def test_production_refuses_mock_providers_and_weak_secrets() -> None:
    strong = SecretStr("x" * 48)
    with pytest.raises(ValidationError, match="Mock"):
        Settings(env="production", jwt_secret=strong, pseudonymization_key=strong)
    with pytest.raises(ValidationError, match="JWT"):
        Settings(env="staging")
    ok = Settings(env="staging", jwt_secret=strong, pseudonymization_key=strong)
    assert ok.env == "staging"


def test_apple_nonce_is_verified_against_sha256() -> None:
    raw = "client-generated-nonce"
    claims = {
        "iss": APPLE_ISSUER,
        "sub": "s1",
        "nonce": hashlib.sha256(raw.encode()).hexdigest(),
        "email": "A@B.com",
        "email_verified": "true",
    }
    ident = validate_claims(AuthProvider.APPLE, claims, [APPLE_ISSUER], raw)
    assert ident.email == "a@b.com" and ident.email_verified is True
    with pytest.raises(AppError):
        validate_claims(AuthProvider.APPLE, claims, [APPLE_ISSUER], "other-nonce")
    with pytest.raises(AppError):
        validate_claims(AuthProvider.APPLE, claims, [APPLE_ISSUER], None)


def test_social_issuer_checked() -> None:
    claims = {"iss": "https://evil.example", "sub": "s"}
    with pytest.raises(AppError):
        validate_claims(AuthProvider.GOOGLE, claims, list(GOOGLE_ISSUERS), None)


def test_migrations_match_models(database_url: str) -> None:
    """Fails if models changed without a migration (alembic check)."""
    backend = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend / "migrations"))
    cfg.set_main_option("sqlalchemy.url", database_url)
    command.check(cfg)
