"""Strict schemas for AI outputs.

Every provider response is re-validated here before it is stored or shown. Free-text fields are
length-capped and rendered as plain text only; providers can never trigger actions.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

SCENE_SCHEMA_VERSION = "1"
INSTRUCTIONS_SCHEMA_VERSION = "1"

ShortText = Annotated[str, Field(min_length=1, max_length=200)]
Unit = Annotated[float, Field(ge=0.0, le=1.0)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


Environment = Literal[
    "beach",
    "mountain",
    "city_street",
    "landmark",
    "park_garden",
    "indoor",
    "restaurant_cafe",
    "desert",
    "forest",
    "waterfront",
    "snow",
    "other",
]
Hazard = Literal[
    "water_edge",
    "cliff_edge",
    "traffic",
    "crowd",
    "uneven_ground",
    "slippery",
    "restricted_area",
    "other",
]


class Lighting(StrictModel):
    quality: Literal["soft", "hard", "mixed", "low"]
    direction: Literal["front", "side", "back", "top", "unknown"]
    time_of_day: Literal["day", "golden_hour", "blue_hour", "night", "indoor", "unknown"]


class SubjectZone(StrictModel):
    label: Annotated[str, Field(min_length=1, max_length=40)]
    # Normalised [x, y, width, height]; qualitative placement only, never metric distances.
    bbox: Annotated[list[Unit], Field(min_length=4, max_length=4)]
    suitability: Literal["good", "ok"]


class SceneAnalysisResult(StrictModel):
    schema_version: Literal["1"] = "1"
    environment: Environment
    lighting: Lighting
    subject_zones: Annotated[list[SubjectZone], Field(max_length=4)]
    hazards: Annotated[list[Hazard], Field(max_length=8)]
    distractions: Annotated[list[Annotated[str, Field(max_length=60)]], Field(max_length=5)]
    suggested_styles: Annotated[list[Annotated[str, Field(max_length=32)]], Field(max_length=4)]
    suggested_orientation: Literal["portrait", "landscape"]
    summary: Annotated[str, Field(min_length=1, max_length=280)]


class CameraSetup(StrictModel):
    orientation: Literal["portrait", "landscape"]
    height: Literal["low", "waist", "chest", "eye", "high"]
    angle: Literal["slightly_up", "straight", "slightly_down"]
    # Relative framing only — the app never claims metric distances.
    framing: Literal["close_up", "half_body", "full_body", "wide"]
    zoom: Literal["0.5x", "1x", "2x"]
    subject_position: Literal["left_third", "center", "right_third"]


class PoseInstructionsContent(StrictModel):
    schema_version: Literal["1"] = "1"
    locale: Annotated[str, Field(min_length=2, max_length=16)]
    title: Annotated[str, Field(min_length=1, max_length=80)]
    summary: Annotated[str, Field(min_length=1, max_length=280)]
    subject_steps: Annotated[list[ShortText], Field(min_length=1, max_length=8)]
    photographer_steps: Annotated[list[ShortText], Field(min_length=1, max_length=8)]
    camera: CameraSetup
    lighting_tip: Annotated[str, Field(max_length=200)] | None = None
    common_mistakes: Annotated[list[ShortText], Field(max_length=5)]
    safety_notes: Annotated[list[ShortText], Field(max_length=5)]
    estimated_setup_minutes: Annotated[int, Field(ge=1, le=30)]
