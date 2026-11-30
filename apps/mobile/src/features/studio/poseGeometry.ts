/** Geometry for drawing COCO-17 pose keypoints with plain Views (no SVG dependency). */
export type Keypoint = [number, number];

export const COCO_EDGES: readonly (readonly [number, number])[] = [
  [5, 6], [5, 7], [7, 9], [6, 8], [8, 10], [5, 11], [6, 12], [11, 12],
  [11, 13], [13, 15], [12, 14], [14, 16], [0, 5], [0, 6],
];

export interface Segment {
  left: number;
  top: number;
  length: number;
  angleDeg: number;
}

/** Each segment is a horizontal bar centred on the midpoint, then rotated into place. */
export function segmentsFor(person: Keypoint[], width: number, height: number, thickness: number): Segment[] {
  if (person.length < 17) return [];
  return COCO_EDGES.map(([a, b]) => {
    const [x1, y1] = [person[a][0] * width, person[a][1] * height];
    const [x2, y2] = [person[b][0] * width, person[b][1] * height];
    const length = Math.hypot(x2 - x1, y2 - y1);
    return {
      left: (x1 + x2) / 2 - length / 2,
      top: (y1 + y2) / 2 - thickness / 2,
      length,
      angleDeg: (Math.atan2(y2 - y1, x2 - x1) * 180) / Math.PI,
    };
  });
}

export function peopleOf(keypoints: unknown): Keypoint[][] {
  if (!keypoints || typeof keypoints !== 'object') return [];
  const people = (keypoints as { people?: unknown }).people;
  if (!Array.isArray(people)) return [];
  return people.filter(
    (p): p is Keypoint[] =>
      Array.isArray(p) && p.every((pt) => Array.isArray(pt) && pt.length === 2 && pt.every(Number.isFinite)),
  );
}
