"""Centralised error model rendered as RFC 9457 problem+json."""

from enum import StrEnum
from typing import Any

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = structlog.get_logger(__name__)

PROBLEM_JSON = "application/problem+json"


class ErrorCode(StrEnum):
    VALIDATION_ERROR = "VALIDATION_ERROR"
    NOT_FOUND = "NOT_FOUND"
    UNAUTHORIZED = "UNAUTHORIZED"
    TOKEN_EXPIRED = "TOKEN_EXPIRED"  # noqa: S105 - error code, not a secret
    FORBIDDEN = "FORBIDDEN"
    CONFLICT = "CONFLICT"
    RATE_LIMITED = "RATE_LIMITED"
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    EMAIL_TAKEN = "EMAIL_TAKEN"
    INVALID_TOKEN = "INVALID_TOKEN"  # noqa: S105 - error code, not a secret
    SESSION_REVOKED = "SESSION_REVOKED"
    ACCOUNT_LOCKED = "ACCOUNT_LOCKED"
    ACCOUNT_PENDING_DELETION = "ACCOUNT_PENDING_DELETION"
    AGE_ATTESTATION_REQUIRED = "AGE_ATTESTATION_REQUIRED"
    CONSENT_REQUIRED = "CONSENT_REQUIRED"
    CONSENT_DOCUMENT_OUTDATED = "CONSENT_DOCUMENT_OUTDATED"
    SOCIAL_TOKEN_INVALID = "SOCIAL_TOKEN_INVALID"  # noqa: S105 - error code, not a secret
    PROVIDER_NOT_CONFIGURED = "PROVIDER_NOT_CONFIGURED"
    FEATURE_DISABLED = "FEATURE_DISABLED"
    MEDIA_NOT_UPLOADED = "MEDIA_NOT_UPLOADED"
    MEDIA_INVALID_STATE = "MEDIA_INVALID_STATE"
    MEDIA_TOO_LARGE = "MEDIA_TOO_LARGE"
    MEDIA_UNSUPPORTED_TYPE = "MEDIA_UNSUPPORTED_TYPE"
    MEDIA_NOT_READY = "MEDIA_NOT_READY"
    INVALID_STATE = "INVALID_STATE"
    REFERENCE_LIMIT = "REFERENCE_LIMIT"
    REFERENCE_IMAGES_REQUIRED = "REFERENCE_IMAGES_REQUIRED"
    SCENE_ANALYSIS_REQUIRED = "SCENE_ANALYSIS_REQUIRED"
    NO_MATCHING_POSES = "NO_MATCHING_POSES"
    INSUFFICIENT_CREDITS = "INSUFFICIENT_CREDITS"
    GENERATION_DISABLED = "GENERATION_DISABLED"
    GENERATION_IN_PROGRESS = "GENERATION_IN_PROGRESS"
    AI_BUDGET_EXHAUSTED = "AI_BUDGET_EXHAUSTED"
    IDEMPOTENCY_KEY_REQUIRED = "IDEMPOTENCY_KEY_REQUIRED"
    IDEMPOTENCY_CONFLICT = "IDEMPOTENCY_CONFLICT"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class AppError(Exception):
    def __init__(
        self,
        code: ErrorCode,
        status: int,
        title: str,
        detail: str | None = None,
        *,
        errors: list[dict[str, Any]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(title)
        self.code = code
        self.status = status
        self.title = title
        self.detail = detail
        self.errors = errors
        self.headers = headers


def not_found(resource: str = "Resource") -> AppError:
    # Same response for "missing" and "not yours" to prevent enumeration (BOLA).
    return AppError(ErrorCode.NOT_FOUND, 404, f"{resource} not found")


def unauthorized(code: ErrorCode = ErrorCode.UNAUTHORIZED, detail: str | None = None) -> AppError:
    return AppError(
        code, 401, "Authentication required", detail, headers={"WWW-Authenticate": "Bearer"}
    )


def forbidden(code: ErrorCode = ErrorCode.FORBIDDEN, detail: str | None = None) -> AppError:
    return AppError(code, 403, "Forbidden", detail)


def _problem(
    request: Request,
    status: int,
    code: str,
    title: str,
    detail: str | None = None,
    errors: list[dict[str, Any]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body: dict[str, Any] = {
        "type": f"https://errors.posepilot.invalid/{code.lower()}",
        "title": title,
        "status": status,
        "code": code,
        "request_id": getattr(request.state, "request_id", None),
    }
    if detail:
        body["detail"] = detail
    if errors:
        body["errors"] = errors
    return JSONResponse(body, status_code=status, media_type=PROBLEM_JSON, headers=headers)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError) -> JSONResponse:
        return _problem(
            request, exc.status, exc.code, exc.title, exc.detail, exc.errors, exc.headers
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Never echo submitted input back (it may contain passwords or tokens).
        errors = [
            {"loc": list(e.get("loc", ())), "msg": e.get("msg"), "type": e.get("type")}
            for e in exc.errors()
        ]
        return _problem(
            request, 422, ErrorCode.VALIDATION_ERROR, "Request validation failed", errors=errors
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = ErrorCode.NOT_FOUND if exc.status_code == 404 else f"HTTP_{exc.status_code}"
        return _problem(request, exc.status_code, code, str(exc.detail))

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled_error", error_type=type(exc).__name__)
        return _problem(request, 500, ErrorCode.INTERNAL_ERROR, "Internal server error")
