"""Application settings loaded from environment variables (12-factor).

Secrets are only ever supplied via environment / secret manager, never committed.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["local", "test", "staging", "production"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="PP_", extra="ignore", env_nested_delimiter="__"
    )

    env: Environment = "local"
    app_name: str = "PosePilot AI"
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"
    log_json: bool = True

    # Database / cache
    database_url: str = "postgresql+asyncpg://posepilot:posepilot@localhost:5432/posepilot"
    database_pool_size: int = 10
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"

    # Auth
    jwt_secret: SecretStr = SecretStr("change-me-local-only-change-me-local-only")
    jwt_issuer: str = "posepilot-api"
    access_token_ttl_seconds: int = 600
    refresh_token_ttl_days: int = 30
    email_token_ttl_minutes: int = 60 * 24
    password_reset_ttl_minutes: int = 30
    pseudonymization_key: SecretStr = SecretStr("change-me-local-pseudonymization-key")
    google_client_ids: list[str] = Field(default_factory=list)
    apple_audiences: list[str] = Field(default_factory=list)

    # Object storage
    s3_bucket: str = "posepilot-local-media"
    s3_region: str = "ap-south-1"
    s3_endpoint_url: str | None = None
    s3_public_endpoint_url: str | None = None
    s3_sse: Literal["AES256", "aws:kms"] = "AES256"
    s3_kms_key_id: str | None = None
    presign_upload_ttl_seconds: int = 300
    presign_download_ttl_seconds: int = 600

    # Media limits
    max_upload_bytes: int = 15 * 1024 * 1024
    max_image_pixels: int = 50_000_000
    max_stored_dimension: int = 4096
    min_image_short_side: int = 512

    # Email
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_use_tls: bool = False
    email_from: str = "PosePilot AI <no-reply@example.invalid>"
    app_link_base_url: str = "posepilot://"

    # Providers
    ai_provider: Literal["mock", "gemini", "openai"] = "mock"
    ai_image_provider: Literal["mock"] = "mock"  # real renderers are added once approved
    gemini_api_key: SecretStr | None = None
    gemini_tier: Literal["free", "paid"] = "free"
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: float = 30.0
    moderation_provider: Literal["mock", "openai"] = "mock"
    email_provider: Literal["smtp", "memory"] = "smtp"

    # Client / platform
    cors_origins: list[str] = Field(default_factory=list)
    min_supported_app_version: str = "0.1.0"
    feature_flags: dict[str, bool] = Field(
        default_factory=lambda: {
            "generation.enabled": False,
            "references.authorized_others": False,
            "guest_mode": True,
        }
    )

    # Rate limits (requests per window)
    rl_auth_per_ip_per_min: int = 20
    rl_login_per_account_per_15min: int = 10
    rl_email_send_per_account_per_hour: int = 5
    rl_uploads_per_user_per_hour: int = 60
    rl_generations_per_user_per_hour: int = 10
    rl_scene_analysis_per_user_per_hour: int = 30

    # Credits (1 credit = 1 preview). Free grant needs a verified email to limit farming.
    credits_per_preview: int = 1
    free_signup_credits: int = 4
    free_credits_require_verified_email: bool = True

    # Generation pipeline
    generation_max_previews: int = 6
    generation_max_attempts_per_pose: int = 2
    generation_stale_after_seconds: int = 900
    generation_max_run_attempts: int = 3
    # Hard daily spend cap across all AI calls (USD micros); jobs are refused once reached.
    ai_daily_budget_micros_usd: int = 20_000_000

    # Observability (OpenTelemetry). Off unless an OTLP endpoint is configured.
    otel_enabled: bool = False
    otel_service_name: str = "posepilot-api"
    otel_exporter_otlp_endpoint: str | None = None

    @model_validator(mode="after")
    def _production_guards(self) -> "Settings":
        if self.env in ("staging", "production"):
            if len(self.jwt_secret.get_secret_value()) < 32 or "change-me" in (
                self.jwt_secret.get_secret_value()
            ):
                raise ValueError("PP_JWT_SECRET must be a strong secret outside local/test")
            if "change-me" in self.pseudonymization_key.get_secret_value():
                raise ValueError("PP_PSEUDONYMIZATION_KEY must be set outside local/test")
            if self.email_provider == "memory":
                raise ValueError("memory email provider is not allowed outside local/test")
            if self.ai_provider == "gemini" and self.gemini_tier == "free":
                # Unpaid tier trains on inputs, allows human review, excludes EEA/UK/CH users.
                raise ValueError("Gemini free tier is not allowed outside local/test")
        if self.env == "production" and (
            self.ai_provider == "mock"
            or self.ai_image_provider == "mock"
            or self.moderation_provider == "mock"
        ):
            raise ValueError("Mock AI/moderation providers are refused in production")
        return self

    @property
    def is_local_like(self) -> bool:
        return self.env in ("local", "test")


@lru_cache
def get_settings() -> Settings:
    return Settings()
