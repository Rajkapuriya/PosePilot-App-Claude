/**
 * Central RTK Query API. Feature modules extend it via `baseApi.injectEndpoints`.
 * All server communication goes through here: auth header, app version, locale,
 * transparent token refresh, and typed problem+json errors.
 */
import {
  createApi,
  fetchBaseQuery,
  type BaseQueryFn,
  type FetchArgs,
  type FetchBaseQueryError,
} from '@reduxjs/toolkit/query/react';

import { env } from '@/config/env';
import { sessionStarted, signedOut } from '@/features/auth/authSlice';
import { createRefreshCoordinator } from '@/features/auth/refreshCoordinator';
import { secureTokenStorage } from '@/features/auth/tokenStorage';
import i18n from '@/i18n';

interface AuthSlice {
  auth: { accessToken: string | null };
}

const rawBaseQuery = fetchBaseQuery({
  baseUrl: env.apiBaseUrl,
  timeout: 20_000,
  prepareHeaders: (headers, { getState }) => {
    const token = (getState() as AuthSlice).auth.accessToken;
    if (token) headers.set('Authorization', `Bearer ${token}`);
    headers.set('X-App-Version', env.appVersion);
    headers.set('Accept-Language', i18n.language);
    return headers;
  },
});

export const refreshCoordinator = createRefreshCoordinator({
  storage: secureTokenStorage,
  request: async (refreshToken) => {
    try {
      const res = await fetch(`${env.apiBaseUrl}/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-App-Version': env.appVersion },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      return { status: res.status, body: await res.json().catch(() => null) };
    } catch {
      return { networkError: true };
    }
  },
});

const NO_REFRESH_PATHS = ['/auth/login', '/auth/register', '/auth/refresh', '/auth/social', '/auth/guest'];

function urlOf(args: string | FetchArgs): string {
  return typeof args === 'string' ? args : args.url;
}

const baseQueryWithReauth: BaseQueryFn<string | FetchArgs, unknown, FetchBaseQueryError> = async (
  args,
  api,
  extraOptions,
) => {
  let result = await rawBaseQuery(args, api, extraOptions);
  if (result.error?.status !== 401 || NO_REFRESH_PATHS.some((p) => urlOf(args).startsWith(p))) {
    return result;
  }
  const outcome = await refreshCoordinator.refresh();
  if (outcome.kind === 'refreshed') {
    api.dispatch(sessionStarted({ accessToken: outcome.tokens.access_token, user: outcome.tokens.user }));
    result = await rawBaseQuery(args, api, extraOptions);
  } else if (outcome.kind === 'signedOut') {
    api.dispatch(signedOut());
    api.dispatch(baseApi.util.resetApiState());
  }
  return result;
};

export const baseApi = createApi({
  reducerPath: 'api',
  baseQuery: baseQueryWithReauth,
  tagTypes: [
    'Me',
    'Consents',
    'Sessions',
    'Media',
    'References',
    'Destinations',
    'Templates',
    'Photoshoots',
    'Job',
    'Poses',
    'Captures',
    'Credits',
  ],
  endpoints: () => ({}),
});
