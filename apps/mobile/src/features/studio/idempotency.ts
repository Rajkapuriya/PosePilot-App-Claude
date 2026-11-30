/**
 * Idempotency keys for POSTs that cost credits. Generated once per user action and reused for
 * retries of that same action, so a flaky network can never charge twice.
 * Format accepted by the API: 8-64 chars of [A-Za-z0-9_-]. Not a secret.
 */
export function newIdempotencyKey(now: number = Date.now(), random: () => number = Math.random): string {
  const rand = Array.from({ length: 3 }, () => Math.floor(random() * 2 ** 32).toString(36)).join('');
  return `pp-${now.toString(36)}-${rand}`.slice(0, 64);
}

export interface PhotoshootAttempt {
  fingerprint: string;
  key: string;
  sessionId?: string;
}

/** Reuses the attempt only while the request is unchanged, so retries never use stale options. */
export function nextAttempt(
  previous: PhotoshootAttempt | null,
  request: unknown,
  makeKey: () => string = newIdempotencyKey,
): PhotoshootAttempt {
  const fingerprint = JSON.stringify(request);
  return previous?.fingerprint === fingerprint ? previous : { fingerprint, key: makeKey() };
}
