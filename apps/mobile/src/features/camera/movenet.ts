/**
 * MoveNet SinglePose Lightning (int8): uint8 [1,192,192,3] in, float32 [1,1,17,3] out, each
 * keypoint (y, x, score) relative to the 192×192 input. Frames are letterboxed ("contain") into
 * that square, so coordinates are mapped back to the frame here.
 */
import type { Joint, Pose } from './pose';

export const MODEL_SIZE = 192;

export function decodeMoveNet(output: ArrayLike<number>, frameWidth: number, frameHeight: number): Pose {
  const scale = MODEL_SIZE / Math.max(frameWidth, frameHeight);
  const contentW = frameWidth * scale;
  const contentH = frameHeight * scale;
  const padX = (MODEL_SIZE - contentW) / 2;
  const padY = (MODEL_SIZE - contentH) / 2;
  const pose: Pose = [];
  for (let i = 0; i < 17; i++) {
    pose.push({
      y: (output[i * 3] * MODEL_SIZE - padY) / contentH,
      x: (output[i * 3 + 1] * MODEL_SIZE - padX) / contentW,
      score: output[i * 3 + 2],
    });
  }
  return pose;
}

/** One-Euro filter (Casiez et al.): smooth when still, responsive when moving. */
export class OneEuro {
  private prev: number | null = null;
  private prevDx = 0;
  private prevT = 0;

  constructor(
    private readonly minCutoff = 1.2,
    private readonly beta = 0.3,
    private readonly dCutoff = 1,
  ) {}

  private static alpha(cutoff: number, dt: number): number {
    const tau = 1 / (2 * Math.PI * cutoff);
    return 1 / (1 + tau / dt);
  }

  next(value: number, tMs: number): number {
    if (this.prev === null) {
      this.prev = value;
      this.prevT = tMs;
      return value;
    }
    const dt = Math.max((tMs - this.prevT) / 1000, 1e-3);
    const dx = (value - this.prev) / dt;
    const aD = OneEuro.alpha(this.dCutoff, dt);
    this.prevDx = aD * dx + (1 - aD) * this.prevDx;
    const a = OneEuro.alpha(this.minCutoff + this.beta * Math.abs(this.prevDx), dt);
    this.prev = a * value + (1 - a) * this.prev;
    this.prevT = tMs;
    return this.prev;
  }
}

/** Smooths every joint; resets when the subject disappears so stale positions never linger. */
export class PoseSmoother {
  private filters: { x: OneEuro; y: OneEuro }[] = [];
  private lastT = 0;

  next(pose: Pose, tMs: number): Pose {
    if (this.filters.length === 0 || tMs - this.lastT > 1000) {
      this.filters = pose.map(() => ({ x: new OneEuro(), y: new OneEuro() }));
    }
    this.lastT = tMs;
    return pose.map((j: Joint, i) => ({
      x: this.filters[i].x.next(j.x, tMs),
      y: this.filters[i].y.next(j.y, tMs),
      score: j.score,
    }));
  }
}
