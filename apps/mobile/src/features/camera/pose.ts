/** Shared keypoint types and helpers (COCO-17 / MoveNet order). Pure and unit-tested. */

export interface Joint {
  x: number; // 0..1 of the upright image, left→right
  y: number; // 0..1, top→bottom
  score: number;
}
export type Pose = Joint[]; // length 17

export const J = {
  nose: 0,
  lShoulder: 5,
  rShoulder: 6,
  lElbow: 7,
  rElbow: 8,
  lWrist: 9,
  rWrist: 10,
  lHip: 11,
  rHip: 12,
  lKnee: 13,
  rKnee: 14,
  lAnkle: 15,
  rAnkle: 16,
} as const;

export const MIN_SCORE = 0.3;
const SWAP = [0, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15];

export const visible = (j: Joint | undefined): j is Joint => !!j && j.score >= MIN_SCORE;

export function visibleCount(pose: Pose): number {
  return pose.filter(visible).length;
}

/** Left/right mirrored pose (joint labels swapped so "left" still means the subject's left). */
export function mirror(pose: Pose): Pose {
  return SWAP.map((i) => ({ ...pose[i], x: 1 - pose[i].x }));
}

/** Template keypoints ({people: [[[x,y]×17]]}) → Pose; null unless exactly one valid person. */
export function targetPose(keypoints: unknown): Pose | null {
  const people = (keypoints as { people?: unknown } | null)?.people;
  if (!Array.isArray(people) || people.length !== 1) return null;
  const person: unknown = people[0];
  if (!Array.isArray(person) || person.length !== 17) return null;
  const ok = person.every((p) => Array.isArray(p) && p.length === 2 && p.every((n) => Number.isFinite(n)));
  return ok ? person.map(([x, y]: [number, number]) => ({ x, y, score: 1 })) : null;
}

/**
 * Template coordinates are relative to its own frame (3:4 portrait or 4:3 landscape). The guided
 * camera is a 3:4 portrait frame, so landscape targets are re-fitted without distortion.
 */
export function fitToPortrait(target: Pose, landscape: boolean): Pose {
  if (!landscape) return target;
  // Landscape frame in units of its height: width 4/3. Portrait frame: width 3/4.
  const pts = target.map((j) => ({ x: j.x * (4 / 3), y: j.y }));
  const xs = pts.map((p) => p.x);
  const ys = pts.map((p) => p.y);
  const [minX, maxX, minY, maxY] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const w = Math.max(maxX - minX, 1e-6);
  const h = Math.max(maxY - minY, 1e-6);
  const scale = Math.min(0.75 / (w * 1.15), 0.8 / h);
  return pts.map((p) => ({
    x: 0.5 + ((p.x - (minX + maxX) / 2) * scale) / 0.75,
    y: 0.92 - (maxY - p.y) * scale,
    score: 1,
  }));
}

export interface Box {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

export function boundingBox(pose: Pose): Box | null {
  const pts = pose.filter(visible);
  if (pts.length < 3) return null;
  return {
    left: Math.min(...pts.map((p) => p.x)),
    right: Math.max(...pts.map((p) => p.x)),
    top: Math.min(...pts.map((p) => p.y)),
    bottom: Math.max(...pts.map((p) => p.y)),
  };
}
