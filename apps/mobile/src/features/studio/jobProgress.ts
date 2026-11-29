/** Pure helpers for the generation progress screen (unit-tested). */
import type { GenerationJob } from '@/services/api/types';

export type JobStatus = GenerationJob['status'];
export type StepKey = 'queued' | 'validating' | 'rendering' | 'done';
export type StepState = 'done' | 'active' | 'pending';

const ORDER: StepKey[] = ['queued', 'validating', 'rendering', 'done'];
const TERMINAL: ReadonlySet<JobStatus> = new Set<JobStatus>(['completed', 'failed', 'cancelled']);

export const POLL_MS = 2000;

export function isTerminal(status: JobStatus | undefined): boolean {
  return status !== undefined && TERMINAL.has(status);
}

/** Real stages reported by the server — never simulated progress. */
export function progressSteps(job: Pick<GenerationJob, 'status' | 'stage'>): { key: StepKey; state: StepState }[] {
  if (isTerminal(job.status)) return ORDER.map((key) => ({ key, state: 'done' as const }));
  const current = ORDER.indexOf(job.stage);
  return ORDER.map((key, i) => ({
    key,
    state: i < current ? ('done' as const) : i === current ? ('active' as const) : ('pending' as const),
  }));
}

/** RTK Query `pollingInterval`: 0 stops polling once the job is finished. */
export function pollInterval(job: Pick<GenerationJob, 'status'> | undefined): number {
  return job && isTerminal(job.status) ? 0 : POLL_MS;
}

export function outcome(job: GenerationJob): 'success' | 'partial' | 'failed' | 'cancelled' | 'running' {
  if (!isTerminal(job.status)) return 'running';
  if (job.status === 'cancelled') return 'cancelled';
  if (job.delivered_count === 0) return 'failed';
  return job.delivered_count < job.requested_count ? 'partial' : 'success';
}
