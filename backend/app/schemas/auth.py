import uuid
from datetime import datetime
from typing import Literal

from pydantic import EmailStr, Field, field_validator

from app.schemas.common import ApiModel
from app.schemas.user import UserOut

PASSWORD_MIN = 10
PASSWORD_MAX = 128


def _check_password(value: str) -> str:
    if value.strip() != value:
        raise ValueError("Password must not start or end with whitespace")
    if not any(c.isalpha() for c in value) or not any(not c.isalpha() for c in value):
        raise ValueError("Password must contain letters and at least one number or symbol")
    return value


class DeviceInfo(ApiModel):
    device_name: str | None = Field(default=None, max_length=100)
    platform: Literal["ios", "android", "web"] | None = None


class RegisterIn(ApiModel):
    email: EmailStr
    password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)
    confirm_over_18: Literal[True]
    locale: str = Field(default="en", max_length=16, pattern=r"^[a-zA-Z]{2,3}(-[a-zA-Z0-9]{2,8})?$")
    device: DeviceInfo | None = None

    _pw = field_validator("password")(_check_password)


class LoginIn(ApiModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=PASSWORD_MAX)
    device: DeviceInfo | None = None


class RefreshIn(ApiModel):
    refresh_token: str = Field(min_length=20, max_length=200)


class LogoutIn(ApiModel):
    refresh_token: str | None = Field(default=None, min_length=20, max_length=200)


class GuestIn(ApiModel):
    confirm_over_18: Literal[True]
    locale: str = Field(default="en", max_length=16)
    device: DeviceInfo | None = None


class GuestUpgradeIn(ApiModel):
    email: EmailStr
    password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)

    _pw = field_validator("password")(_check_password)


class SocialIn(ApiModel):
    provider: Literal["google", "apple"]
    id_token: str = Field(min_length=20, max_length=8192)
    nonce: str | None = Field(default=None, max_length=256)
    device: DeviceInfo | None = None


class TokenIn(ApiModel):
    token: str = Field(min_length=20, max_length=200)


class EmailIn(ApiModel):
    email: EmailStr


class ResetPasswordIn(ApiModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str = Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)

    _pw = field_validator("new_password")(_check_password)


class TokenPair(ApiModel):
    access_token: str
    refresh_token: str
    token_type: Literal["Bearer"] = "Bearer"  # noqa: S105
    expires_in: int
    user: UserOut
    is_new_user: bool = False


class SessionOut(ApiModel):
    id: uuid.UUID
    device_name: str | None
    platform: str | None
    created_at: datetime
    last_used_at: datetime
    current: bool = False
