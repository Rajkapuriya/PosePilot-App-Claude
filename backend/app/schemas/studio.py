"""Request/response models for Phase 2: references, destinations, poses, photoshoots, captures,
credits. Output models never include storage keys; image access is via short-lived signed URLs.
"""

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import Field

from app.models.capture import CaptureMode
from app.models.destination import AnalysisStatus
from app.models.media import MediaStatus
from app.models.photoshoot import JobStage, JobStatus, PoseStatus
from app.models.pose import Difficulty, Orientation, PoseCategory, Posture
from app.models.reference import ReferenceImageRole, ReferenceRelationship
from app.schemas.ai import PoseInstructionsContent, SceneAnalysisResult
from app.schemas.common import ApiModel

AccessibilityTag = Literal["seated", "wheelchair_friendly", "low_mobility", "no_arms_raised"]
StyleSlug = Literal[
    "casual", "travel", "editorial", "candid", "street", "cinematic", "calm", "joyful",
    "romantic", "cosy", "business",
]  # fmt: skip
STYLES: tuple[str, ...] = StyleSlug.__args__  # type: ignore[attr-defined]


class SignedImage(ApiModel):
    media_id: uuid.UUID
    status: MediaStatus
    url: str | None = None
    expires_in: int | None = None
    width: int | None = None
    height: int | None = None
    quality_hints: list[str] = Field(default_factory=list)
    rejection_code: str | None = None


# ---------------------------------------------------------------- references
class ReferenceProfileIn(ApiModel):
    label: Annotated[str, Field(min_length=1, max_length=60)]
    relationship: ReferenceRelationship = ReferenceRelationship.SELF
    # Required: the photos show the user, or an adult who explicitly authorised this use.
    confirm_authorized: bool


class ReferenceProfilePatch(ApiModel):
    label: Annotated[str, Field(min_length=1, max_length=60)]


class ReferenceImageIn(ApiModel):
    media_id: uuid.UUID
    role: ReferenceImageRole = ReferenceImageRole.OTHER


class ReferenceImageOut(ApiModel):
    id: uuid.UUID
    role: ReferenceImageRole
    image: SignedImage


class ReferenceProfileOut(ApiModel):
    id: uuid.UUID
    label: str
    relationship: ReferenceRelationship
    images: list[ReferenceImageOut]
    ready_image_count: int
    max_images: int
    created_at: datetime


# -------------------------------------------------------------- destinations
class DestinationIn(ApiModel):
    media_id: uuid.UUID
    name: Annotated[str, Field(max_length=80)] | None = None


class DestinationPatch(ApiModel):
    name: Annotated[str, Field(max_length=80)] | None


class DestinationOut(ApiModel):
    id: uuid.UUID
    name: str | None
    image: SignedImage
    analysis_status: AnalysisStatus
    analysis_error: str | None
    analysis: SceneAnalysisResult | None = None
    analysis_provider: str | None = None
    created_at: datetime


# ------------------------------------------------------------------- library
class StyleOut(ApiModel):
    slug: str
    i18n_key: str


class PoseTemplateOut(ApiModel):
    id: uuid.UUID
    slug: str
    title: str
    description: str
    category: PoseCategory
    posture: Posture
    difficulty: Difficulty
    orientation: Orientation
    participants_min: int
    participants_max: int
    environment_tags: list[str]
    style_tags: list[str]
    accessibility_tags: list[str]
    setup_minutes: int
    target_keypoints: dict[str, Any]
    is_favorite: bool = False


class PoseTemplateDetailOut(PoseTemplateOut):
    guidance: dict[str, Any]
    asset_licence: str


# --------------------------------------------------------------- photoshoots
class PhotoshootIn(ApiModel):
    destination_id: uuid.UUID
    reference_profile_ids: Annotated[list[uuid.UUID], Field(min_length=1, max_length=2)]
    participants: Annotated[int, Field(ge=1, le=2)] = 1
    style: StyleSlug = "casual"
    category: PoseCategory | None = None
    posture: Posture | None = None
    max_difficulty: Difficulty = Difficulty.HARD
    orientation: Literal["portrait", "landscape"] = "portrait"
    accessibility_tags: Annotated[list[AccessibilityTag], Field(max_length=4)] = Field(
        default_factory=list
    )
    # Short free text forwarded to providers as *data* inside a fixed prompt template.
    outfit_note: Annotated[str, Field(max_length=120)] | None = None
    requested_count: Annotated[int, Field(ge=1, le=6)] = 4


class PhotoshootOut(ApiModel):
    id: uuid.UUID
    destination_id: uuid.UUID | None
    reference_profile_ids: list[uuid.UUID]
    participants: int
    style: str
    category: PoseCategory | None
    posture: Posture | None
    max_difficulty: Difficulty
    orientation: Orientation
    accessibility_tags: list[str]
    outfit_note: str | None
    requested_count: int
    credit_cost: int
    latest_job: "GenerationJobSummary | None" = None
    cover: SignedImage | None = None
    created_at: datetime


class GenerationJobSummary(ApiModel):
    id: uuid.UUID
    status: JobStatus
    stage: JobStage
    requested_count: int
    delivered_count: int
    failed_count: int
    created_at: datetime


class CreditsSummary(ApiModel):
    reserved: int
    settled: int
    refunded: int


class GeneratedPoseOut(ApiModel):
    id: uuid.UUID
    job_id: uuid.UUID
    position: int
    status: PoseStatus
    error_code: str | None
    template_id: uuid.UUID | None
    title: str | None
    preview: SignedImage | None
    is_ai_generated: bool
    is_mock: bool
    provider: str | None
    is_favorite: bool
    delivered_at: datetime | None


class GenerationJobOut(GenerationJobSummary):
    session_id: uuid.UUID
    error_code: str | None
    provider: str
    is_mock: bool
    cancel_requested: bool
    credits: CreditsSummary
    poses: list[GeneratedPoseOut]
    updated_at: datetime


class PoseDetailOut(GeneratedPoseOut):
    session_id: uuid.UUID
    instructions: PoseInstructionsContent | None
    target_keypoints: dict[str, Any] | None
    template: PoseTemplateOut | None


# ------------------------------------------------------------------ captures
class CaptureAlignment(ApiModel):
    """Summary of on-device guidance at the moment of capture (no frames, no keypoints, no GPS)."""

    score: Annotated[int, Field(ge=0, le=100)]
    state: Literal["adjust", "almost", "hold"]
    visible_joints: Annotated[int, Field(ge=0, le=17)]
    mode: Literal["solo", "tripod"]


class CaptureIn(ApiModel):
    media_id: uuid.UUID
    generated_pose_id: uuid.UUID | None = None
    template_id: uuid.UUID | None = None
    capture_mode: CaptureMode = CaptureMode.UPLOAD
    alignment: CaptureAlignment | None = None


class CaptureFeedbackIn(ApiModel):
    rating: Annotated[int, Field(ge=1, le=5)] | None = None
    success: bool | None = None


class CaptureOut(ApiModel):
    id: uuid.UUID
    capture_mode: CaptureMode
    photo: SignedImage
    generated_pose_id: uuid.UUID | None
    template_id: uuid.UUID | None
    # Side-by-side comparison target: the AI preview (or None for library templates).
    compare_preview: SignedImage | None
    compare_is_mock: bool = False
    compare_title: str | None
    alignment: CaptureAlignment | None
    user_rating: int | None
    success: bool | None
    created_at: datetime


# ------------------------------------------------------------------- credits
class CreditBalanceOut(ApiModel):
    available: int
    reserved: int
    credits_per_preview: int


class LedgerEntryOut(ApiModel):
    id: uuid.UUID
    entry_type: str
    available_delta: int
    reserved_delta: int
    available_after: int
    reason: str
    job_id: uuid.UUID | None
    created_at: datetime


PhotoshootOut.model_rebuild()
