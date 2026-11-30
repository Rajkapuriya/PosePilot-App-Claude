/** Session lifecycle helpers shared by sign-in, bootstrap and sign-out flows. */
import type { AppDispatch } from '@/store';
import { baseApi, refreshCoordinator } from '@/services/api/baseApi';
import type { TokenPair } from '@/services/api/types';

import { sessionStarted, signedOut } from './authSlice';
import { secureTokenStorage, type TokenStorage } from './tokenStorage';

export async function completeSignIn(
  dispatch: AppDispatch,
  tokens: TokenPair,
  storage: TokenStorage = secureTokenStorage,
): Promise<void> {
  await storage.setRefreshToken(tokens.refresh_token);
  dispatch(sessionStarted({ accessToken: tokens.access_token, user: tokens.user }));
}

/** Restore a session at app start by rotating the stored refresh token. */
export async function bootstrapSession(dispatch: AppDispatch): Promise<void> {
  const outcome = await refreshCoordinator.refresh();
  if (outcome.kind === 'refreshed') {
    dispatch(sessionStarted({ accessToken: outcome.tokens.access_token, user: outcome.tokens.user }));
  } else {
    // 'unavailable' (offline) also lands on sign-in; the stored token is kept so the
    // next launch can restore the session once connectivity returns.
    dispatch(signedOut());
  }
}

export async function signOutLocally(
  dispatch: AppDispatch,
  storage: TokenStorage = secureTokenStorage,
): Promise<void> {
  await storage.clear();
  dispatch(signedOut());
  dispatch(baseApi.util.resetApiState());
}
