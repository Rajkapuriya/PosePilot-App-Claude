import {
  AUTO_COOLDOWN_MS,
  AUTO_COUNTDOWN_MS,
  INITIAL_GUIDANCE,
  limbMessage,
  lightTip,
  matchPose,
  nextAuto,
  nextGuidance,
  rollDegrees,
  shouldSpeak,
  type AutoPhase,
  type Guidance,
} from '@/features/camera/guidance';
import { decodeMoveNet, OneEuro, PoseSmoother } from '@/features/camera/movenet';
import { guidedTarget, OFFLINE_POSES, offlinePose } from '@/features/camera/offlinePoses';
import { J, mirror, targetPose, type Pose } from '@/features/camera/pose';

const live = (slug: string): Pose => guidedTarget(offlinePose(slug)!).pose!.map((j) => ({ ...j, score: 0.9 }));
const target = (slug: string): Pose => guidedTarget(offlinePose(slug)!).pose!;

/** Rotate a limb (joint and everything after it) around its parent by degrees in real space. */
function rotate(pose: Pose, pivot: number, joints: number[], deg: number): Pose {
  const r = (deg * Math.PI) / 180;
  const out = pose.map((j) => ({ ...j }));
  const p = pose[pivot];
  for (const i of joints) {
    const dx = (pose[i].x - p.x) * 0.75;
    const dy = pose[i].y - p.y;
    out[i].x = p.x + (dx * Math.cos(r) + dy * Math.sin(r)) / 0.75;
    out[i].y = p.y + (dy * Math.cos(r) - dx * Math.sin(r));
  }
  return out;
}
const shift = (pose: Pose, dx: number): Pose => pose.map((j) => ({ ...j, x: j.x + dx }));

function step(prev: Guidance, pose: Pose, slug: string, now: number, allowMirror = false): Guidance {
  const { upperOnly } = guidedTarget(offlinePose(slug)!);
  return nextGuidance(prev, { now, live: pose, target: target(slug), upperOnly, allowMirror });
}

describe('matching', () => {
  it('scores every bundled single-person pose 100 against itself', () => {
    for (const p of OFFLINE_POSES) {
      const { pose, upperOnly } = guidedTarget(p);
      if (p.participants_max > 1) {
        expect([p.slug, pose]).toEqual([p.slug, null]); // two people: steps only
        continue;
      }
      expect([p.slug, matchPose(pose!, pose!, upperOnly, false).score]).toEqual([p.slug, 100]);
    }
  });

  it('does not depend on position or size, only on pose', () => {
    const small = live('hands-on-hips').map((j) => ({ ...j, x: 0.3 + (j.x - 0.5) * 0.6, y: 0.2 + j.y * 0.6 }));
    expect(matchPose(small, target('hands-on-hips'), false, false).score).toBe(100);
  });

  it('a clearly different pose scores low', () => {
    expect(matchPose(live('arms-wide-open'), target('hands-behind-back'), false, false).score!).toBeLessThan(80);
  });

  it('accepts the mirror image only when allowed', () => {
    const flipped = mirror(live('friendly-wave'));
    const strict = matchPose(flipped, target('friendly-wave'), true, false).score!;
    const relaxed = matchPose(flipped, target('friendly-wave'), true, true);
    expect(relaxed).toMatchObject({ score: 100, mirrored: true });
    expect(strict).toBeLessThan(80);
  });

  it('refuses to judge when too little of the body is visible', () => {
    const half = live('hands-on-hips').map((j, i) => ({ ...j, score: i >= J.lHip ? 0.1 : 0.9 }));
    expect(matchPose(half, target('hands-on-hips'), false, false).score).toBeNull();
    expect(matchPose(half, target('friendly-wave'), true, false).score).not.toBeNull();
  });

  it('names the right limb and direction from the subject’s side', () => {
    const t = target('three-quarter-turn');
    const raisedLeft = rotate(live('three-quarter-turn'), J.lShoulder, [J.lElbow, J.lWrist], 60);
    const raisedRight = rotate(live('three-quarter-turn'), J.rShoulder, [J.rElbow, J.rWrist], -60);
    expect(limbMessage(matchPose(raisedLeft, t, false, false).worst!)).toMatch(/LeftArm|LeftForearm/);
    expect(limbMessage({ limb: 'lUpperArm', signed: 40 })).toBe('raiseLeftArm');
    expect(limbMessage({ limb: 'lUpperArm', signed: -40 })).toBe('lowerLeftArm');
    expect(limbMessage({ limb: 'rUpperArm', signed: -40 })).toBe('raiseRightArm');
    expect(limbMessage(matchPose(raisedRight, t, false, false).worst!)).toMatch(/RightArm|RightForearm/);
    // Arm already too high → must be told to lower it.
    const upper = matchPose(raisedLeft, t, true, false).worst!;
    if (upper.limb === 'lUpperArm') expect(limbMessage(upper)).toBe('lowerLeftArm');
  });
});

describe('guidance state machine', () => {
  const slug = 'hands-on-hips';

  it('needs the pose held for 800 ms before saying hold', () => {
    let g = step(INITIAL_GUIDANCE, live(slug), slug, 1000);
    expect([g.state, g.message]).toEqual(['almost', 'holdStill']);
    g = step(g, live(slug), slug, 1500);
    expect(g.state).toBe('almost');
    g = step(g, live(slug), slug, 1900);
    expect([g.state, g.message, g.framingOk]).toEqual(['hold', 'perfect', true]);
  });

  it('losing the pose restarts the hold timer', () => {
    let g = step(INITIAL_GUIDANCE, live(slug), slug, 0);
    g = step(g, live('arms-wide-open'), slug, 500);
    expect(g.goodSince).toBeNull();
    g = step(g, live(slug), slug, 900);
    g = step(g, live(slug), slug, 1400);
    expect(g.state).toBe('almost');
  });

  it('asks for position before pose, from the subject’s point of view', () => {
    // Appearing too far image-left means moving toward image-right = the subject's own left.
    expect(step(INITIAL_GUIDANCE, shift(live(slug), -0.2), slug, 0).message).toBe('moveLeft');
    expect(step(INITIAL_GUIDANCE, shift(live(slug), 0.2), slug, 0).message).toBe('moveRight');
    const tiny = live(slug).map((j) => ({ ...j, x: 0.5 + (j.x - 0.5) * 0.4, y: 0.5 + (j.y - 0.5) * 0.4 }));
    expect(step(INITIAL_GUIDANCE, tiny, slug, 0).message).toBe('comeCloser');
    const cut = live(slug).map((j) => ({ ...j, y: j.y * 1.3 }));
    expect(step(INITIAL_GUIDANCE, cut, slug, 0).message).toBe('stepBack');
  });

  it('gives no score and a neutral message when nobody is visible', () => {
    const nobody = live(slug).map((j) => ({ ...j, score: 0.05 }));
    expect(step(INITIAL_GUIDANCE, nobody, slug, 0)).toMatchObject({
      state: 'notVisible',
      message: 'noPerson',
      score: null,
    });
  });

  it('keeps an instruction on screen long enough to act on', () => {
    const left = rotate(live(slug), J.lShoulder, [J.lElbow, J.lWrist], 90);
    const right = rotate(live(slug), J.rShoulder, [J.rElbow, J.rWrist], -90);
    const first = step(INITIAL_GUIDANCE, left, slug, 1000);
    const soon = step(first, right, slug, 1300);
    const later = step(soon, right, slug, 2600);
    if (first.state === soon.state) expect(soon.message).toBe(first.message);
    expect(later.message).not.toBe(first.message);
  });
});

describe('speech and auto-capture', () => {
  it('debounces speech and repeats rarely', () => {
    expect(shouldSpeak({ lastKey: null, lastAt: 0 }, 'stepBack', 1)).toBe(true);
    const said = { lastKey: 'stepBack' as const, lastAt: 1000 };
    expect(shouldSpeak(said, 'moveLeft', 2500)).toBe(false);
    expect(shouldSpeak(said, 'moveLeft', 3000)).toBe(true);
    expect(shouldSpeak(said, 'stepBack', 5000)).toBe(false);
    expect(shouldSpeak(said, 'stepBack', 7000)).toBe(true);
  });

  it('never fires unless enabled, held, and counted down; then cools down', () => {
    expect(nextAuto({ kind: 'idle' }, false, 'hold', 0)).toEqual({ phase: { kind: 'idle' }, fire: false });
    let s: { phase: AutoPhase; fire: boolean } = nextAuto({ kind: 'idle' }, true, 'almost', 0);
    expect(s.phase.kind).toBe('idle');
    s = nextAuto(s.phase, true, 'hold', 0);
    expect(s).toEqual({ phase: { kind: 'counting', until: AUTO_COUNTDOWN_MS }, fire: false });
    expect(nextAuto(s.phase, true, 'adjust', 500).phase.kind).toBe('idle'); // pose lost → abort
    expect(nextAuto(s.phase, false, 'hold', AUTO_COUNTDOWN_MS).fire).toBe(false); // switched off
    s = nextAuto(s.phase, true, 'hold', AUTO_COUNTDOWN_MS);
    expect(s.fire).toBe(true);
    s = nextAuto(s.phase, true, 'hold', AUTO_COUNTDOWN_MS + 10);
    expect(s.fire).toBe(false);
    s = nextAuto(s.phase, true, 'hold', AUTO_COUNTDOWN_MS + AUTO_COOLDOWN_MS + 10);
    expect(s.phase.kind).toBe('idle');
  });

  it('light tips and level', () => {
    expect(lightTip(30, 60)).toBe('tooDark');
    expect(lightTip(90, 200)).toBe('backlit');
    expect(lightTip(240, 240)).toBe('tooBright');
    expect(lightTip(120, 130)).toBeNull();
    expect(lightTip(null, 120)).toBeNull();
    expect(rollDegrees(0, -1)).toBeCloseTo(0); // iOS sign
    expect(rollDegrees(0, 1)).toBeCloseTo(0); // Android sign
    expect(rollDegrees(0.5, 0.5)).toBeCloseTo(45);
  });
});

describe('MoveNet decoding', () => {
  it('undoes the letterbox for a 3:4 frame and reads (y, x, score)', () => {
    const out = new Array<number>(51).fill(0);
    out[0] = 0.5; // y
    out[1] = 0.125; // left edge of the 144-px-wide content inside 192
    out[2] = 0.8;
    out[3] = 1;
    out[4] = 0.875;
    const pose = decodeMoveNet(out, 480, 640);
    expect(pose[0].x).toBeCloseTo(0);
    expect(pose[0].y).toBeCloseTo(0.5);
    expect(pose[0].score).toBeCloseTo(0.8);
    expect(pose[1].x).toBeCloseTo(1);
    expect(pose[1].y).toBeCloseTo(1);
    const wide = decodeMoveNet(out, 640, 480);
    expect(wide[0].y).toBeCloseTo(0.5);
    expect(wide[0].x).toBeCloseTo(0.125);
  });

  it('smooths jitter but follows real movement', () => {
    const f = new OneEuro();
    let jitter = 0;
    for (let i = 0; i < 30; i++) jitter = f.next(0.5 + (i % 2 ? 0.01 : -0.01), i * 80);
    expect(Math.abs(jitter - 0.5)).toBeLessThan(0.008);
    let moved = 0;
    for (let i = 30; i < 45; i++) moved = f.next(0.9, i * 80);
    expect(moved).toBeGreaterThan(0.88);
  });

  it('forgets old positions after the subject has been gone', () => {
    const s = new PoseSmoother();
    const at = (x: number): Pose => Array.from({ length: 17 }, () => ({ x, y: 0.5, score: 1 }));
    s.next(at(0.1), 0);
    expect(s.next(at(0.9), 5000)[0].x).toBe(0.9);
  });
});

describe('targets', () => {
  it('rejects malformed keypoints', () => {
    for (const bad of [null, {}, { people: [] }, { people: [[[0, 0]]] }, { people: [Array(17).fill(['x', 1])] }]) {
      expect(targetPose(bad)).toBeNull();
    }
  });

  it('landscape targets keep their proportions and stay inside the portrait frame', () => {
    const p = offlinePose('lean-back-on-hands')!;
    const raw = targetPose(p.target_keypoints)!;
    const fit = guidedTarget(p).pose!;
    const angle = (a: Pose, w: number, i: number, j: number) =>
      Math.atan2((a[j].x - a[i].x) * w, a[j].y - a[i].y);
    for (const [i, j] of [[5, 7], [11, 13], [13, 15]]) {
      expect(angle(fit, 0.75, i, j)).toBeCloseTo(angle(raw, 4 / 3, i, j), 2);
    }
    expect(fit.every((j) => j.x >= 0 && j.x <= 1 && j.y >= 0 && j.y <= 1)).toBe(true);
  });
});
