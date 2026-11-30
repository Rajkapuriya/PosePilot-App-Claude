import { createSlice, type PayloadAction } from '@reduxjs/toolkit';

import type { User } from '@/services/api/types';

export type AuthStatus = 'bootstrapping' | 'signedOut' | 'signedIn';

export interface AuthState {
  status: AuthStatus;
  /** In memory only — never persisted. */
  accessToken: string | null;
  user: User | null;
}

const initialState: AuthState = { status: 'bootstrapping', accessToken: null, user: null };

const authSlice = createSlice({
  name: 'auth',
  initialState,
  reducers: {
    sessionStarted(state, action: PayloadAction<{ accessToken: string; user: User }>) {
      state.status = 'signedIn';
      state.accessToken = action.payload.accessToken;
      state.user = action.payload.user;
    },
    userUpdated(state, action: PayloadAction<User>) {
      state.user = action.payload;
    },
    signedOut(): AuthState {
      return { ...initialState, status: 'signedOut' };
    },
  },
});

export const { sessionStarted, userUpdated, signedOut } = authSlice.actions;
export const authReducer = authSlice.reducer;
