/**
 * Single-flight refresh-token rotation.
 *
 * The backend treats re-use of an already-rotated refresh token as theft and revokes the
 * whole session, so concurrent 401s must share ONE refresh request.
 */
import type { TokenPair } from '@/services/api/types';

import type { TokenStorage } from './tokenStorage';

export type RefreshOutcome =
  | { kind: 'refreshed'; tokens: TokenPair }
  | { kind: 'signedOut' } // no token, or server rejected it — the session is over
  | { kind: 'unavailable' }; // network/server problem — keep the session, try later

export type RefreshRequest = (
  refreshToken: string,
) => Promise<{ status: number; body: unknown } | { networkError: true }>;

export interface RefreshCoordinatorDeps {
  storage: TokenStorage;
  request: RefreshRequest;
}

export function createRefreshCoordinator({ storage, request }: RefreshCoordinatorDeps) {
  let inFlight: Promise<RefreshOutcome> | null = null;

  async function run(): Promise<RefreshOutcome> {
    const token = await storage.getRefreshToken();
    if (!token) return { kind: 'signedOut' };
    const response = await request(token);
    if ('networkError' in response) return { kind: 'unavailable' };
    if (response.status === 200) {
      const tokens = response.body as TokenPair;
      await storage.setRefreshToken(tokens.refresh_token);
      return { kind: 'refreshed', tokens };
    }
    if (response.status === 401 || response.status === 403) {
      await storage.clear();
      return { kind: 'signedOut' };
    }
    return { kind: 'unavailable' };
  }

  return {
    refresh(): Promise<RefreshOutcome> {
      if (!inFlight) {
        inFlight = run().finally(() => {
          inFlight = null;
        });
      }
      return inFlight;
    },
  };
}

export type RefreshCoordinator = ReturnType<typeof createRefreshCoordinator>;
