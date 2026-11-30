"""Deterministic instruction composer.

Builds schema-valid instructions from a template's authored guidance plus scene analysis.
Used by the mock writer, and by real writers as the fail-closed fallback when an LLM response
cannot be validated. Text is English; localisation is done by real writers (or reviewed
translations later) — the stored `locale` always states the actual language.
"""

from app.providers.ai.ports import InstructionRequest
from app.schemas.ai import CameraSetup, PoseInstructionsContent, SceneAnalysisResult

_HEIGHT = {
    "low": "Hold the phone low, around knee height.",
    "waist": "Hold the phone at waist height.",
    "chest": "Hold the phone at chest height.",
    "eye": "Hold the phone at the subject's eye level.",
    "high": "Hold the phone a little above head height.",
}
_ANGLE = {
    "slightly_up": "Tilt the phone slightly upward.",
    "straight": "Keep the phone straight and level.",
    "slightly_down": "Tilt the phone slightly downward.",
}
_FRAMING = {
    "close_up": "Frame the head and shoulders.",
    "half_body": "Frame from the waist up.",
    "full_body": "Fit the whole body, leaving a little space above the head and below the feet.",
    "wide": "Step back and include plenty of the scene around the subject.",
}
_ZOOM = {
    "0.5x": "Switch to the 0.5x (ultra-wide) lens.",
    "1x": "Use the main 1x lens.",
    "2x": "Use 2x zoom for a more flattering, compressed look.",
}
_POSITION = {
    "left_third": "Place the subject on the left third of the frame.",
    "center": "Keep the subject in the centre of the frame.",
    "right_third": "Place the subject on the right third of the frame.",
}
_HAZARD_NOTES = {
    "water_edge": "Stay well back from the water's edge.",
    "cliff_edge": "Keep a safe distance from edges and drops.",
    "traffic": "Stay out of the road and watch for vehicles.",
    "crowd": "Be considerate of people nearby and keep your belongings close.",
    "uneven_ground": "The ground looks uneven — avoid quick moves.",
    "slippery": "The surface may be slippery — move carefully.",
    "restricted_area": "Respect barriers, signs and local rules.",
}
_SAFETY_TAG_NOTES = {
    "dynamic": "Only move or jump on flat, dry, open ground.",
    "jump": "Never jump near edges, water, stairs or traffic.",
    "railing": "Never sit on, lean over or climb a railing.",
}


def lighting_tip(scene: SceneAnalysisResult | None) -> str | None:
    if scene is None:
        return None
    light = scene.lighting
    if light.direction == "back":
        return (
            "The light is behind the subject — turn them slightly toward it "
            "or tap the face to expose."
        )
    if light.quality == "low" or light.time_of_day == "night":
        return "Low light: hold very still, brace your elbows, or use the timer."
    if light.quality == "hard":
        return "Harsh light: look for open shade, or turn the face away from direct sun."
    if light.time_of_day == "golden_hour":
        return "Golden light — face the subject toward the sun for warm, soft tones."
    return None


def safety_notes(scene: SceneAnalysisResult | None, safety_tags: list[str]) -> list[str]:
    notes: list[str] = []
    for hazard in scene.hazards if scene else []:
        note = _HAZARD_NOTES.get(hazard)
        if note and note not in notes:
            notes.append(note)
    for tag in safety_tags:
        note = _SAFETY_TAG_NOTES.get(tag)
        if note and note not in notes:
            notes.append(note)
    if not notes:
        notes.append("Stay aware of your surroundings while posing.")
    return notes[:5]


def compose_instructions(req: InstructionRequest) -> PoseInstructionsContent:
    cam = dict(req.guidance.get("camera", {}))
    cam["orientation"] = req.pose.orientation
    camera = CameraSetup.model_validate(cam)
    photographer = [
        _HEIGHT[camera.height],
        _ANGLE[camera.angle],
        _ZOOM[camera.zoom],
        _FRAMING[camera.framing],
        _POSITION[camera.subject_position],
    ]
    tip = req.guidance.get("photographer_tip")
    if tip:
        photographer.append(str(tip))
    return PoseInstructionsContent(
        locale="en",
        title=req.pose.title,
        summary=req.pose.description,
        subject_steps=list(req.guidance.get("subject_steps", []))[:8],
        photographer_steps=photographer[:8],
        camera=camera,
        lighting_tip=lighting_tip(req.scene),
        common_mistakes=list(req.guidance.get("common_mistakes", []))[:5],
        safety_notes=safety_notes(req.scene, req.safety_tags),
        estimated_setup_minutes=max(1, min(req.setup_minutes, 30)),
    )
