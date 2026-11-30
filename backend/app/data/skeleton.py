"""Tiny 2-D stick-figure kinematics used to author pose-template target keypoints.

Output is COCO-17 order (MoveNet compatible), normalised to the image (x right, y down).
Angles are in image space: 0° points straight down, +90° to image-right, ±180° up.
The subject's *left* side appears on the image *right* (subject faces the camera).

These are approximate authored targets for overlays and matching; Phase 3 refines them from
real captures (with consent) or server-side pose extraction on accepted previews.
"""

import math

Point = tuple[float, float]
Limb = tuple[float, float]  # (upper segment angle, lower segment angle relative to upper)

COCO17 = (
    "nose",
    "left_eye",
    "right_eye",
    "left_ear",
    "right_ear",
    "left_shoulder",
    "right_shoulder",
    "left_elbow",
    "right_elbow",
    "left_wrist",
    "right_wrist",
    "left_hip",
    "right_hip",
    "left_knee",
    "right_knee",
    "left_ankle",
    "right_ankle",
)


def _dir(deg: float) -> Point:
    r = math.radians(deg)
    return (math.sin(r), math.cos(r))


def _add(p: Point, d: Point, k: float) -> Point:
    return (p[0] + d[0] * k, p[1] + d[1] * k)


def _chain(origin: Point, limb: Limb, upper: float, lower: float) -> tuple[Point, Point]:
    mid = _add(origin, _dir(limb[0]), upper)
    end = _add(mid, _dir(limb[0] + limb[1]), lower)
    return mid, end


def figure(
    *,
    la: Limb = (10, -5),
    ra: Limb = (-10, 5),
    ll: Limb = (4, 0),
    rl: Limb = (-4, 0),
    lean: float = 0.0,
    head_turn: float = 0.0,
    body_turn: float = 0.0,
    thigh: float = 1.0,
    shin: float = 1.0,
    box: tuple[float, float, float] = (0.5, 0.92, 0.78),
) -> list[list[float]]:
    """Return 17 [x, y] square-space keypoints; `box=(centre_x, bottom_y, height)`."""
    up = _dir(180 - lean)
    perp = (-up[1], up[0])
    hip_c: Point = (0.0, 0.0)
    neck = _add(hip_c, up, 0.30)
    narrow = 1 - 0.5 * min(abs(body_turn), 1.0)
    l_sh, r_sh = _add(neck, perp, 0.11 * narrow), _add(neck, perp, -0.11 * narrow)
    l_hip, r_hip = _add(hip_c, perp, 0.075 * narrow), _add(hip_c, perp, -0.075 * narrow)
    l_el, l_wr = _chain(l_sh, la, 0.15, 0.13)
    r_el, r_wr = _chain(r_sh, ra, 0.15, 0.13)
    l_kn, l_an = _chain(l_hip, ll, 0.24 * thigh, 0.24 * shin)
    r_kn, r_an = _chain(r_hip, rl, 0.24 * thigh, 0.24 * shin)
    nose = _add(_add(neck, up, 0.12), perp, 0.03 * head_turn)
    eye_c = _add(nose, up, 0.02)
    ear_c = _add(nose, up, 0.01)
    spread = 0.025 * (1 - 0.6 * abs(head_turn))
    pts: list[Point] = [
        nose,
        _add(eye_c, perp, spread),
        _add(eye_c, perp, -spread),
        _add(ear_c, perp, 0.055 - 0.03 * head_turn),
        _add(ear_c, perp, -0.055 - 0.03 * head_turn),
        l_sh,
        r_sh,
        l_el,
        r_el,
        l_wr,
        r_wr,
        l_hip,
        r_hip,
        l_kn,
        r_kn,
        l_an,
        r_an,
    ]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    cx, bottom, height = box
    scale = height / max(max(ys) - min(ys), 1e-6)
    mid_x = (max(xs) + min(xs)) / 2
    return [
        [
            cx + (x - mid_x) * scale,
            bottom - (max(ys) - y) * scale,
        ]
        for x, y in pts
    ]


FRAME_ASPECT = {"portrait": 3 / 4, "landscape": 4 / 3}  # width / height


def fit_frame(people: list[list[list[float]]], orientation: str) -> list[list[list[float]]]:
    """Convert square-space figures to frame-normalised coordinates without distorting them.

    Figures are drawn in square space; the stored x is a fraction of the frame *width*, so it is
    divided by the frame aspect. The group keeps its horizontal centre and is scaled down (feet
    stay put) if it would leave the frame.
    """
    aspect = FRAME_ASPECT.get(orientation, FRAME_ASPECT["portrait"])
    xs = [p[0] for person in people for p in person]
    bottom = max(p[1] for person in people for p in person)
    mid = (min(xs) + max(xs)) / 2
    half = (max(xs) - min(xs)) / 2 / aspect
    scale = min(1.0, 0.47 / half) if half else 1.0
    centre = min(max(mid, 0.03 + half * scale), 0.97 - half * scale)
    return [
        [
            [
                round(centre + (x - mid) / aspect * scale, 4),
                round(bottom - (bottom - y) * scale, 4),
            ]
            for x, y in person
        ]
        for person in people
    ]


def keypoints(*people: list[list[float]]) -> dict[str, object]:
    return {"format": "coco17", "coords": "normalized_xy", "people": list(people)}
