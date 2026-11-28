"""Content-moderation port.

The mock adapter is for local development and tests only; Settings refuses it in production.
A real adapter (e.g. a provider moderation endpoint) is added in Phase 2 after provider approval.
"""

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ModerationResult:
    allowed: bool
    provider: str
    flagged_categories: list[str] = field(default_factory=list)
    needs_human_review: bool = False


class ModerationService(Protocol):
    async def moderate_image(self, data: bytes, content_type: str) -> ModerationResult: ...


class MockModerationService:
    """Allows everything. Clearly labelled so results are never mistaken for real moderation."""

    def __init__(self, blocked_sha256: set[str] | None = None) -> None:
        self._blocked = blocked_sha256 or set()

    async def moderate_image(self, data: bytes, content_type: str) -> ModerationResult:
        import hashlib

        digest = hashlib.sha256(data).hexdigest()
        if digest in self._blocked:
            return ModerationResult(allowed=False, provider="mock", flagged_categories=["test"])
        return ModerationResult(allowed=True, provider="mock")
