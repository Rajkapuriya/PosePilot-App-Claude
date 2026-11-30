import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import Field, field_validator

from app.schemas.common import ApiModel

STYLE_SLUG = r"^[a-z0-9][a-z0-9-]{0,47}$"


class ProfileOut(ApiModel):
    display_name: str | None
    preferred_styles: list[str]
    accessibility: dict[str, Any]
    notification_prefs: dict[str, Any]
    personalization_enabled: bool
    retention_days: int | None


class UserOut(ApiModel):
    id: uuid.UUID
    email: str | None
    is_guest: bool
    email_verified: bool
    age_attested: bool
    locale: str
    role: str
    status: str
    created_at: datetime
    profile: ProfileOut | None

    @classmethod
    def from_user(cls, user: Any) -> "UserOut":
        return cls(
            id=user.id,
            email=user.email,
            is_guest=user.is_guest,
            email_verified=user.email_verified_at is not None,
            age_attested=user.age_attested_at is not None,
            locale=user.locale,
            role=str(user.role),
            status=str(user.status),
            created_at=user.created_at,
            profile=ProfileOut.model_validate(user.profile) if user.profile else None,
        )


class AccessibilityPrefs(ApiModel):
    seated_poses_only: bool = False
    avoid_floor_poses: bool = False
    voice_guidance_default: bool = False
    reduced_motion: bool = False
    extended_countdown: bool = False


class NotificationPrefs(ApiModel):
    generation_updates: bool = True
    credit_alerts: bool = True
    subscription_reminders: bool = True
    photography_reminders: bool = False
    trip_reminders: bool = False


class UserPatch(ApiModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    locale: Literal["en", "hi", "gu"] | None = None
    preferred_styles: list[str] | None = Field(default=None, max_length=12)
    accessibility: AccessibilityPrefs | None = None
    notification_prefs: NotificationPrefs | None = None
    personalization_enabled: bool | None = None
    retention_days: int | None = Field(default=None, ge=30, le=3650)

    @field_validator("preferred_styles")
    @classmethod
    def _styles(cls, v: list[str] | None) -> list[str] | None:
        import re

        if v is None:
            return v
        for s in v:
            if not re.fullmatch(STYLE_SLUG, s):
                raise ValueError("Invalid style identifier")
        return list(dict.fromkeys(v))


class AgeAttestationIn(ApiModel):
    confirm_over_18: Literal[True]


class DeleteAccountIn(ApiModel):
    password: str | None = Field(default=None, max_length=128)
    confirm: Literal["DELETE"]
