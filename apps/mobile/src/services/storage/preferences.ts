/**
 * Non-secret local preferences (MMKV). Never store tokens or personal data here —
 * tokens belong in SecureStore.
 */
import { createMMKV } from 'react-native-mmkv';

const store = createMMKV({ id: 'posepilot.preferences' });

const KEYS = {
  locale: 'locale',
  onboardingDone: 'onboardingDone',
} as const;

export const preferences = {
  getLocale: (): string | undefined => store.getString(KEYS.locale),
  setLocale: (locale: string): void => store.set(KEYS.locale, locale),
  isOnboardingDone: (): boolean => store.getBoolean(KEYS.onboardingDone) ?? false,
  setOnboardingDone: (): void => store.set(KEYS.onboardingDone, true),
  clearAll: (): void => store.clearAll(),
};
