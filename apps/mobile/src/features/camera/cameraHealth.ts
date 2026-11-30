/**
 * Decides when a camera problem is real. VisionCamera reports harmless events (a torch request
 * before the session is attached, a request cancelled by a reconfiguration) through the same
 * `onError` as fatal ones, so an error only matters if the camera is not running shortly after.
 * Pure; the hook below adds the timers.
 */
import { useCallback, useEffect, useReducer } from 'react';

export const START_TIMEOUT_MS = 8000;
export const ERROR_GRACE_MS = 2000;

export interface CameraHealth {
  /** Changing this remounts the camera. */
  attempt: number;
  running: boolean;
  interrupted: boolean;
  /** Live analysis was switched off because the camera would not start with it. */
  framesOff: boolean;
  lastError: string | null;
  failed: boolean;
}

export const INITIAL_HEALTH: CameraHealth = {
  attempt: 0,
  running: false,
  interrupted: false,
  framesOff: false,
  lastError: null,
  failed: false,
};

export type HealthEvent =
  | { type: 'started' }
  | { type: 'stopped' }
  | { type: 'interrupted'; on: boolean }
  | { type: 'error'; message: string }
  | { type: 'deadline'; framesOn: boolean }
  | { type: 'retry' };

export function healthReducer(h: CameraHealth, e: HealthEvent): CameraHealth {
  switch (e.type) {
    case 'started':
      return { ...h, running: true, interrupted: false, failed: false, lastError: null };
    case 'stopped':
      return { ...h, running: false };
    case 'interrupted':
      return { ...h, interrupted: e.on };
    case 'error':
      // Fatal errors arrive after 'stopped'; anything reported while running is harmless.
      return h.running ? h : { ...h, lastError: e.message };
    case 'deadline':
      // Another app holds the camera: the system resumes it, so wait instead of failing.
      if (h.running || h.interrupted || h.failed) return h;
      // Some devices cannot combine preview, full-size photo and analysis: keep the camera
      // usable without live guidance rather than showing nothing.
      if (e.framesOn && !h.framesOff) return { ...h, framesOff: true, attempt: h.attempt + 1 };
      return { ...h, failed: true };
    case 'retry':
      return { ...INITIAL_HEALTH, attempt: h.attempt + 1 };
  }
}

/** `active`: the camera is mounted and should be running. */
export function useCameraHealth(active: boolean, framesOn: boolean) {
  const [health, dispatch] = useReducer(healthReducer, INITIAL_HEALTH);
  const { running, failed, attempt, lastError, interrupted } = health;

  useEffect(() => {
    if (!active || running || failed || interrupted) return;
    const timer = setTimeout(
      () => dispatch({ type: 'deadline', framesOn }),
      lastError === null ? START_TIMEOUT_MS : ERROR_GRACE_MS,
    );
    return () => clearTimeout(timer);
  }, [active, running, failed, interrupted, attempt, lastError, framesOn]);

  const onError = useCallback((error: Error) => {
    if (__DEV__) console.warn('Camera reported:', error.message);
    dispatch({ type: 'error', message: error.message });
  }, []);
  const onStarted = useCallback(() => dispatch({ type: 'started' }), []);
  const onStopped = useCallback(() => dispatch({ type: 'stopped' }), []);
  const onInterruptionStarted = useCallback(() => dispatch({ type: 'interrupted', on: true }), []);
  const onInterruptionEnded = useCallback(() => dispatch({ type: 'interrupted', on: false }), []);
  const retry = useCallback(() => dispatch({ type: 'retry' }), []);

  return {
    health,
    retry,
    handlers: { onError, onStarted, onStopped, onInterruptionStarted, onInterruptionEnded },
  };
}
