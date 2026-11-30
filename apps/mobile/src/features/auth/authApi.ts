import { Platform } from 'react-native';
import * as Device from 'expo-device';

import { baseApi } from '@/services/api/baseApi';
import type { DeviceInfo, SessionInfo, TokenPair, User } from '@/services/api/types';

export function currentDevice(): DeviceInfo {
  const platform = Platform.OS === 'ios' || Platform.OS === 'android' ? Platform.OS : 'web';
  return { device_name: Device.modelName?.slice(0, 100) ?? null, platform };
}

export const authApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    login: build.mutation<TokenPair, { email: string; password: string }>({
      query: (body) => ({ url: '/auth/login', method: 'POST', body: { ...body, device: currentDevice() } }),
    }),
    register: build.mutation<TokenPair, { email: string; password: string; locale: string }>({
      query: (body) => ({
        url: '/auth/register',
        method: 'POST',
        body: { ...body, confirm_over_18: true, device: currentDevice() },
      }),
    }),
    guest: build.mutation<TokenPair, { locale: string }>({
      query: (body) => ({
        url: '/auth/guest',
        method: 'POST',
        body: { ...body, confirm_over_18: true, device: currentDevice() },
      }),
    }),
    logout: build.mutation<void, void>({
      query: () => ({ url: '/auth/logout', method: 'POST', body: {} }),
    }),
    logoutAll: build.mutation<{ message: string }, void>({
      query: () => ({ url: '/auth/logout-all', method: 'POST' }),
    }),
    forgotPassword: build.mutation<{ message: string }, { email: string }>({
      query: (body) => ({ url: '/auth/forgot-password', method: 'POST', body }),
    }),
    resetPassword: build.mutation<{ message: string }, { token: string; new_password: string }>({
      query: (body) => ({ url: '/auth/reset-password', method: 'POST', body }),
    }),
    verifyEmail: build.mutation<{ message: string }, { token: string }>({
      query: (body) => ({ url: '/auth/verify-email', method: 'POST', body }),
      invalidatesTags: ['Me'],
    }),
    resendVerification: build.mutation<{ message: string }, void>({
      query: () => ({ url: '/auth/resend-verification', method: 'POST' }),
    }),
    sessions: build.query<SessionInfo[], void>({
      query: () => '/auth/sessions',
      providesTags: ['Sessions'],
    }),
    revokeSession: build.mutation<void, string>({
      query: (id) => ({ url: `/auth/sessions/${encodeURIComponent(id)}`, method: 'DELETE' }),
      invalidatesTags: ['Sessions'],
    }),
    me: build.query<User, void>({
      query: () => '/users/me',
      providesTags: ['Me'],
    }),
  }),
});

export const {
  useLoginMutation,
  useRegisterMutation,
  useGuestMutation,
  useLogoutMutation,
  useLogoutAllMutation,
  useForgotPasswordMutation,
  useResetPasswordMutation,
  useVerifyEmailMutation,
  useResendVerificationMutation,
  useSessionsQuery,
  useRevokeSessionMutation,
  useMeQuery,
} = authApi;
