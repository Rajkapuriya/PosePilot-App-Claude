import { newIdempotencyKey, nextAttempt } from '@/features/studio/idempotency';
import { isTerminal, outcome, pollInterval, POLL_MS, progressSteps } from '@/features/studio/jobProgress';
import { toQuery } from '@/features/studio/libraryFilters';
import { COCO_EDGES, peopleOf, segmentsFor, type Keypoint } from '@/features/studio/poseGeometry';
import { templateQuery } from '@/features/studio/studioApi';
import type { GenerationJob } from '@/services/api/types';

function job(overrides: Partial<GenerationJob>): GenerationJob {
  return {
    id: 'j1',
    session_id: 's1',
    status: 'running',
    stage: 'rendering',
    requested_count: 4,
    delivered_count: 0,
    failed_count: 0,
    created_at: '2026-11-29T00:00:00Z',
    updated_at: '2026-11-29T00:00:00Z',
    error_code: null,
    provider: 'mock',
    is_mock: true,
    cancel_requested: false,
    credits: { reserved: 4, settled: 0, refunded: 0 },
    poses: [],
    ...overrides,
  };
}

describe('job progress', () => {
  it('shows real stages: done before current, active, then pending', () => {
    expect(progressSteps(job({ status: 'running', stage: 'validating' }))).toEqual([
      { key: 'queued', state: 'done' },
      { key: 'validating', state: 'active' },
      { key: 'rendering', state: 'pending' },
      { key: 'done', state: 'pending' },
    ]);
    expect(progressSteps(job({ status: 'failed', stage: 'validating' })).every((s) => s.state === 'done')).toBe(true);
  });

  it('polls until terminal, then stops', () => {
    expect(pollInterval(undefined)).toBe(POLL_MS);
    expect(pollInterval(job({ status: 'queued' }))).toBe(POLL_MS);
    expect(pollInterval(job({ status: 'completed' }))).toBe(0);
    expect(isTerminal('cancelled')).toBe(true);
    expect(isTerminal('running')).toBe(false);
  });

  it('classifies outcomes for honest messaging', () => {
    expect(outcome(job({ status: 'running' }))).toBe('running');
    expect(outcome(job({ status: 'completed', delivered_count: 4 }))).toBe('success');
    expect(outcome(job({ status: 'completed', delivered_count: 1 }))).toBe('partial');
    expect(outcome(job({ status: 'failed', delivered_count: 0 }))).toBe('failed');
    expect(outcome(job({ status: 'cancelled', delivered_count: 2 }))).toBe('cancelled');
  });
});

describe('idempotency keys', () => {
  it('match the API format and differ per action', () => {
    const a = newIdempotencyKey();
    const b = newIdempotencyKey();
    expect(a).toMatch(/^[A-Za-z0-9_-]{8,64}$/);
    expect(a).not.toEqual(b);
    expect(newIdempotencyKey(1, () => 0.5)).toEqual(newIdempotencyKey(1, () => 0.5));
  });
});

describe('photoshoot attempts', () => {
  it('reuses session and key for a retry, but never after options change', () => {
    const first = nextAttempt(null, { count: 4 });
    first.sessionId = 's1';
    expect(nextAttempt(first, { count: 4 })).toBe(first);
    const changed = nextAttempt(first, { count: 2 });
    expect(changed.sessionId).toBeUndefined();
    expect(changed.key).not.toBe(first.key);
  });
});

describe('pose geometry', () => {
  const person: Keypoint[] = Array.from({ length: 17 }, (_, i) => [0.5, i / 20] as Keypoint);

  it('produces one rotated bar per COCO edge, centred on the joint midpoint', () => {
    person[5] = [0.25, 0.25];
    person[6] = [0.75, 0.25];
    const segs = segmentsFor(person, 200, 400, 4);
    expect(segs).toHaveLength(COCO_EDGES.length);
    const shoulders = segs[0]; // edge 5-6: horizontal, 100 px long
    expect(shoulders.length).toBeCloseTo(100);
    expect(shoulders.angleDeg).toBeCloseTo(0);
    expect(shoulders.left).toBeCloseTo(50);
    expect(shoulders.top).toBeCloseTo(98);
  });

  it('ignores malformed keypoint payloads', () => {
    expect(peopleOf(null)).toEqual([]);
    expect(peopleOf({ people: [[['x', 1]]] })).toEqual([]);
    expect(peopleOf({ people: [person] })).toHaveLength(1);
    expect(segmentsFor(person.slice(0, 5), 100, 100, 2)).toEqual([]);
  });
});

describe('library filters', () => {
  it('maps quick filters to API query parameters', () => {
    expect(templateQuery({})).toBe('/pose-templates');
    const q = toQuery(new Set(['seated', 'wheelchair', 'couples', 'easy', 'saved']), '  bench ');
    expect(templateQuery(q)).toBe(
      '/pose-templates?posture=seated&participants=2&max_difficulty=easy&accessibility=wheelchair_friendly&q=bench&favorites=true',
    );
    expect(toQuery(new Set(), '')).toEqual({
      posture: undefined,
      accessibility: undefined,
      participants: undefined,
      max_difficulty: undefined,
      favorites: undefined,
      q: undefined,
    });
  });
});
