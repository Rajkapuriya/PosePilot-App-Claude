/**
 * Runtime configuration. Only EXPO_PUBLIC_* variables are inlined into the bundle, so
 * nothing secret may ever be placed here (provider keys live on the backend only).
 */
import Constants from 'expo-constants';

function required(name: string, value: string | undefined): string {
  if (!value) {
    throw new Error(`Missing ${name}. Copy apps/mobile/.env.example to apps/mobile/.env`);
  }
  return value;
}

const apiUrl = required('EXPO_PUBLIC_API_URL', process.env.EXPO_PUBLIC_API_URL).replace(/\/+$/, '');

export const env = {
  apiBaseUrl: `${apiUrl}/api/v1`,
  appVersion: Constants.expoConfig?.version ?? '0.0.0',
  appName: Constants.expoConfig?.name ?? 'PosePilot AI',
  googleWebClientId: process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID ?? '',
} as const;
