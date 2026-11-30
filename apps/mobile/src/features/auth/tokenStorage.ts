/**
 * Refresh-token persistence in the platform keystore (iOS Keychain / Android Keystore).
 * Access tokens are kept in memory only.
 */
import * as SecureStore from 'expo-secure-store';

const REFRESH_KEY = 'pp.refreshToken';
const OPTIONS: SecureStore.SecureStoreOptions = {
  // Not migrated to new devices via backups; unavailable while the device is locked.
  keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY,
};

export interface TokenStorage {
  getRefreshToken(): Promise<string | null>;
  setRefreshToken(token: string): Promise<void>;
  clear(): Promise<void>;
}

export const secureTokenStorage: TokenStorage = {
  getRefreshToken: () => SecureStore.getItemAsync(REFRESH_KEY, OPTIONS),
  setRefreshToken: (token) => SecureStore.setItemAsync(REFRESH_KEY, token, OPTIONS),
  clear: () => SecureStore.deleteItemAsync(REFRESH_KEY, OPTIONS),
};
