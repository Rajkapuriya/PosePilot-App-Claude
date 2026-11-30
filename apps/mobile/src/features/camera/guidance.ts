/**
 * Pose matching and guidance. Pure: all inputs explicit, no clocks, no I/O.
 * One instruction at a time, spoken from the subject's point of view. Distances are only ever
 * relative ("step back a little"); nothing here judges appearance.
 */
import { boundingBox, J, mirror, visible, visibleCount, type Pose } from './pose';

const ASPECT = 3 / 4; // the guided camera frame (width / height)

type LimbId =
  | 'torso'
  | 'lUpperArm'
  | 'lForearm'
  | 'rUpperArm'
  | 'rForearm'
  | 'lThigh'
  | 'lShin'
  | 'rThigh'
  | 'rShin';

const LIMBS: { id: LimbId; from: number; to: number; weight: number; upper: boolean }[] = [
  { id: 'lUpperArm', from: J.lShoulder, to: J.lElbow, weight: 1.2, upper: true },
  { id: 'lForearm', from: J.lElbow, to: J.lWrist, weight: 1, upper: true },
  { id: 'rUpperArm', from: J.rShoulder, to: J.rElbow, weight: 1.2, upper: true },
  { id: 'rForearm', from: J.rElbow, to: J.rWrist, weight: 1, upper: true },
  { id: 'lThigh', from: J.lHip, to: J.lKnee, weight: 0.8, upper: false },
  { id: 'lShin', from: J.lKnee, to: J.lAnkle, weight: 0.6, upper: false },
  { id: 'rThigh', from: J.rHip, to: J.rKnee, weight: 0.8, upper: false },
  { id: 'rShin', from: J.rKnee, to: J.rAnkle, weight: 0.6, upper: false },
];
const TORSO_WEIGHT = 1.2;
const TOLERANCE_DEG = 14; // authored targets are approximate; this much off still counts as right
const MAX_ERROR_DEG = 75;
const REQUIRED_COVERAGE = 0.6;

export type MessageKey =
  | 'noPerson'
  | 'stepBack'
  | 'comeCloser'
  | 'moveLeft'
  | 'moveRight'
  | 'leanLeft'
  | 'leanRight'
  | 'raiseLeftArm'
  | 'lowerLeftArm'
  | 'raiseRightArm'
  | 'lowerRightArm'
  | 'adjustLeftForearm'
  | 'adjustRightForearm'
  | 'adjustLeftLeg'
  | 'adjustRightLeg'
  | 'holdStill'
  | 'perfect';

export interface MatchResult {
  score: number | null; // null: not enough of the body is visible to judge
  mirrored: boolean;
  worst: { limb: LimbId; signed: number } | null;
}

interface Dir {
  angle: number; // 0 = straight down, +90 = image right, ±180 = up
  ok: boolean;
}

function direction(pose: Pose, from: number, to: number): Dir {
  const [a, b] = [pose[from], pose[to]];
  return {
    ok: visible(a) && visible(b),
    angle: (Math.atan2((b.x - a.x) * ASPECT, b.y - a.y) * 180) / Math.PI,
  };
}

function torsoDirection(pose: Pose): Dir {
  const idx = [J.lShoulder, J.rShoulder, J.lHip, J.rHip];
  if (!idx.every((i) => visible(pose[i]))) return { ok: false, angle: 0 };
  const mid = (a: number, b: number) => ({ x: (pose[a].x + pose[b].x) / 2, y: (pose[a].y + pose[b].y) / 2 });
  const hip = mid(J.lHip, J.rHip);
  const neck = mid(J.lShoulder, J.rShoulder);
  // 0 = upright, positive = leaning toward image right.
  return { ok: true, angle: (Math.atan2((neck.x - hip.x) * ASPECT, hip.y - neck.y) * 180) / Math.PI };
}

function angleDiff(a: number, b: number): number {
  return ((a - b + 540) % 360) - 180;
}

function matchOnce(live: Pose, target: Pose, upperOnly: boolean): Omit<MatchResult, 'mirrored'> {
  let total = 0;
  let sum = 0;
  let possible = 0;
  let worst: MatchResult['worst'] = null;
  let worstCost = 0;
  const add = (id: LimbId, weight: number, l: Dir, t: Dir) => {
    possible += weight;
    if (!l.ok) return;
    const signed = angleDiff(t.angle, l.angle);
    const cost = Math.min(Math.max(Math.abs(signed) - TOLERANCE_DEG, 0) / (MAX_ERROR_DEG - TOLERANCE_DEG), 1);
    total += weight;
    sum += weight * (1 - cost);
    if (cost * weight > worstCost) {
      worstCost = cost * weight;
      worst = { limb: id, signed };
    }
  };
  add('torso', TORSO_WEIGHT, torsoDirection(live), torsoDirection(target));
  for (const limb of LIMBS) {
    if (upperOnly && !limb.upper) continue;
    add(limb.id, limb.weight, direction(live, limb.from, limb.to), direction(target, limb.from, limb.to));
  }
  if (total / possible < REQUIRED_COVERAGE) return { score: null, worst: null };
  return { score: Math.round((sum / total) * 100), worst };
}

/** A mirrored version of a pose is just as valid, so the closer of the two is used. */
export function matchPose(live: Pose, target: Pose, upperOnly: boolean, allowMirror: boolean): MatchResult {
  const direct = { ...matchOnce(live, target, upperOnly), mirrored: false };
  if (!allowMirror) return direct;
  const flipped = { ...matchOnce(live, mirror(target), upperOnly), mirrored: true };
  // Small bias toward the unmirrored target so the overlay does not flicker between the two.
  return (flipped.score ?? -1) > (direct.score ?? -1) + 5 ? flipped : direct;
}

/** Where the subject is in the frame. Subject faces the camera: image right = their left. */
export function framingMessage(live: Pose, target: Pose, upperOnly: boolean): MessageKey | null {
  const box = boundingBox(live);
  const goal = boundingBox(target);
  if (!box || !goal) return 'noPerson';
  const tooBig = box.top < 0.02 || (!upperOnly && box.bottom > 0.985) || box.right - box.left > 0.96;
  if (tooBig) return 'stepBack';
  const size = (b: { top: number; bottom: number }) => b.bottom - b.top;
  if (!upperOnly && size(box) < size(goal) * 0.6) return 'comeCloser';
  const offset = (box.left + box.right) / 2 - (goal.left + goal.right) / 2;
  if (offset < -0.14) return 'moveLeft';
  if (offset > 0.14) return 'moveRight';
  return null;
}

export function limbMessage(worst: NonNullable<MatchResult['worst']>): MessageKey {
  const { limb, signed } = worst;
  switch (limb) {
    case 'torso':
      return signed > 0 ? 'leanLeft' : 'leanRight'; // toward image right = subject's left
    case 'lUpperArm':
      return signed > 0 ? 'raiseLeftArm' : 'lowerLeftArm'; // left arm opens toward image right
    case 'rUpperArm':
      return signed < 0 ? 'raiseRightArm' : 'lowerRightArm';
    case 'lForearm':
      return 'adjustLeftForearm';
    case 'rForearm':
      return 'adjustRightForearm';
    case 'lThigh':
    case 'lShin':
      return 'adjustLeftLeg';
    case 'rThigh':
    case 'rShin':
      return 'adjustRightLeg';
  }
}

export type GuidanceState = 'notVisible' | 'adjust' | 'almost' | 'hold';

export interface Guidance {
  state: GuidanceState;
  message: MessageKey;
  messageSince: number;
  score: number | null;
  mirrored: boolean;
  goodSince: number | null; // when the score first crossed the hold threshold
  framingOk: boolean;
}

export const INITIAL_GUIDANCE: Guidance = {
  state: 'notVisible',
  message: 'noPerson',
  messageSince: 0,
  score: null,
  mirrored: false,
  goodSince: null,
  framingOk: false,
};

const ALMOST_ENTER = 70;
const ALMOST_EXIT = 62;
const HOLD_ENTER = 86;
const HOLD_EXIT = 78;
const HOLD_MS = 800;
const MESSAGE_MIN_MS = 1200;

export interface GuidanceInput {
  now: number;
  live: Pose;
  target: Pose;
  upperOnly: boolean;
  allowMirror: boolean;
}

export function nextGuidance(prev: Guidance, input: GuidanceInput): Guidance {
  const { now, live, target, upperOnly, allowMirror } = input;
  const match = matchPose(live, target, upperOnly, allowMirror);
  const effective = match.mirrored ? mirror(target) : target;

  let state: GuidanceState;
  let message: MessageKey;
  let goodSince: number | null = null;
  let framingOk = false;

  if (visibleCount(live) < 4) {
    state = 'notVisible';
    message = 'noPerson';
  } else {
    const framing = framingMessage(live, effective, upperOnly);
    framingOk = framing === null;
    if (match.score === null) {
      state = 'notVisible';
      message = framing === 'comeCloser' ? 'comeCloser' : 'stepBack';
    } else if (framing) {
      state = 'adjust';
      message = framing;
    } else {
      const good = match.score >= (prev.goodSince !== null ? HOLD_EXIT : HOLD_ENTER);
      const near = match.score >= (prev.state === 'adjust' ? ALMOST_ENTER : ALMOST_EXIT);
      if (good) {
        goodSince = prev.goodSince ?? now;
        const steady = now - goodSince >= HOLD_MS;
        state = steady ? 'hold' : 'almost';
        message = steady ? 'perfect' : 'holdStill';
      } else {
        state = near ? 'almost' : 'adjust';
        message = match.worst ? limbMessage(match.worst) : 'holdStill';
      }
    }
  }

  // Keep an instruction up long enough to act on, unless things got better or the subject left.
  const rank = { notVisible: 0, adjust: 1, almost: 2, hold: 3 } as const;
  const improved = rank[state] > rank[prev.state];
  const keep =
    message !== prev.message &&
    prev.messageSince > 0 &&
    !improved &&
    state !== 'notVisible' &&
    prev.state === state &&
    now - prev.messageSince < MESSAGE_MIN_MS;
  const shown = keep ? prev.message : message;
  return {
    state,
    message: shown,
    messageSince: shown === prev.message ? prev.messageSince : now,
    score: match.score,
    mirrored: match.mirrored,
    goodSince,
    framingOk,
  };
}

// ---------------------------------------------------------------- speech
export interface SpeechState {
  lastKey: MessageKey | null;
  lastAt: number;
}
const SPEECH_GAP_MS = 2000;
const SPEECH_REPEAT_MS = 6000;

/** Speaks new instructions at most every 2 s and repeats an unchanged one every 6 s. */
export function shouldSpeak(prev: SpeechState, key: MessageKey, now: number): boolean {
  const since = now - prev.lastAt;
  if (prev.lastKey === null) return true;
  return key === prev.lastKey ? since >= SPEECH_REPEAT_MS && key !== 'perfect' : since >= SPEECH_GAP_MS;
}

// ---------------------------------------------------------- auto capture
export type AutoPhase =
  | { kind: 'idle' }
  | { kind: 'counting'; until: number }
  | { kind: 'cooldown'; until: number };

export const AUTO_COUNTDOWN_MS = 2000;
export const AUTO_COOLDOWN_MS = 4000;

/** Opt-in. Starts on a steady HOLD, aborts if the pose is lost, and never re-fires immediately. */
export function nextAuto(
  phase: AutoPhase,
  enabled: boolean,
  state: GuidanceState,
  now: number,
): { phase: AutoPhase; fire: boolean } {
  if (!enabled) return { phase: { kind: 'idle' }, fire: false };
  switch (phase.kind) {
    case 'idle':
      return state === 'hold'
        ? { phase: { kind: 'counting', until: now + AUTO_COUNTDOWN_MS }, fire: false }
        : { phase, fire: false };
    case 'counting':
      if (state !== 'hold' && state !== 'almost') return { phase: { kind: 'idle' }, fire: false };
      return now >= phase.until
        ? { phase: { kind: 'cooldown', until: now + AUTO_COOLDOWN_MS }, fire: true }
        : { phase, fire: false };
    case 'cooldown':
      return now >= phase.until ? { phase: { kind: 'idle' }, fire: false } : { phase, fire: false };
  }
}

// -------------------------------------------------------------- lighting
export type LightTip = 'tooDark' | 'tooBright' | 'backlit';

/** Luma means 0..255 for the subject area and the rest of the frame (null if unknown). */
export function lightTip(subject: number | null, background: number): LightTip | null {
  const level = subject ?? background;
  if (level < 45) return 'tooDark';
  if (subject !== null && background - subject > 70) return 'backlit';
  if (level > 225) return 'tooBright';
  return null;
}

/** Degrees the phone is rolled away from upright, from accelerometer x/y (sign-convention free). */
export function rollDegrees(x: number, y: number): number {
  return (Math.atan2(Math.abs(x), Math.abs(y)) * 180) / Math.PI;
}
