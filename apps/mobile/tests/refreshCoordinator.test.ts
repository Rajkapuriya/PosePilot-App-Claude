import { createRefreshCoordinator, type RefreshRequest } from '@/features/auth/refreshCoordinator';
import type { TokenStorage } from '@/features/auth/tokenStorage';

function memoryStorage(initial: string | null): TokenStorage & { value: string | null } {
  const s = {
    value: initial,
    getRefreshToken: async () => s.value,
    setRefreshToken: async (t: string) => {
      s.value = t;
    },
    clear: async () => {
      s.value = null;
    },
  };
  return s;
}

const tokens = (refresh: string) => ({
  access_token: 'access',
  refresh_token: refresh,
  token_type: 'Bearer',
  expires_in: 600,
  is_new_user: false,
  user: { id: 'u1' },
});

describe('refresh coordinator', () => {
  it('shares one in-flight request between concurrent callers (prevents reuse detection)', async () => {
    const storage = memoryStorage('old');
    let release!: () => void;
    const gate = new Promise<void>((r) => (release = r));
    const request = jest.fn<ReturnType<RefreshRequest>, Parameters<RefreshRequest>>(async () => {
      await gate;
      return { status: 200, body: tokens('new') };
    });
    const coordinator = createRefreshCoordinator({ storage, request });

    const calls = [coordinator.refresh(), coordinator.refresh(), coordinator.refresh()];
    release();
    const outcomes = await Promise.all(calls);

    expect(request).toHaveBeenCalledTimes(1);
    expect(request).toHaveBeenCalledWith('old');
    expect(outcomes.every((o) => o.kind === 'refreshed')).toBe(true);
    expect(storage.value).toBe('new');
  });

  it('starts a new request after the previous one settles', async () => {
    const storage = memoryStorage('t1');
    const request = jest.fn(async (token: string) => ({ status: 200, body: tokens(`${token}+`) }));
    const coordinator = createRefreshCoordinator({ storage, request });
    await coordinator.refresh();
    await coordinator.refresh();
    expect(request.mock.calls.map((c) => c[0])).toEqual(['t1', 't1+']);
  });

  it('signs out and clears storage when the server rejects the token', async () => {
    const storage = memoryStorage('stolen');
    const coordinator = createRefreshCoordinator({
      storage,
      request: async () => ({ status: 401, body: { code: 'SESSION_REVOKED' } }),
    });
    await expect(coordinator.refresh()).resolves.toEqual({ kind: 'signedOut' });
    expect(storage.value).toBeNull();
  });

  it('keeps the session when the network is unavailable', async () => {
    const storage = memoryStorage('keep-me');
    const coordinator = createRefreshCoordinator({ storage, request: async () => ({ networkError: true }) });
    await expect(coordinator.refresh()).resolves.toEqual({ kind: 'unavailable' });
    expect(storage.value).toBe('keep-me');
  });

  it('treats server errors as temporary', async () => {
    const storage = memoryStorage('keep-me');
    const coordinator = createRefreshCoordinator({ storage, request: async () => ({ status: 503, body: null }) });
    await expect(coordinator.refresh()).resolves.toEqual({ kind: 'unavailable' });
    expect(storage.value).toBe('keep-me');
  });

  it('is signed out without a stored token and makes no request', async () => {
    const request = jest.fn();
    const coordinator = createRefreshCoordinator({ storage: memoryStorage(null), request });
    await expect(coordinator.refresh()).resolves.toEqual({ kind: 'signedOut' });
    expect(request).not.toHaveBeenCalled();
  });
});
