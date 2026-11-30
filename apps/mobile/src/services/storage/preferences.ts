/**
 * Non-secret local preferences (MMKV). Never store tokens or personal data here —
 * tokens belong in SecureStore.
 */
import { createMMKV } from 'react-native-mmkv';

const store = createMMKV({ id: 'posepilot.preferences' });

const KEYS = {
  locale: 'locale',
  onboardingDone: 'onboardingDone',
  voice: 'camera.voice',
  haptics: 'camera.haptics',
} as const;

export const preferences = {
  getLocale: (): string | undefined => store.getString(KEYS.locale),
  setLocale: (locale: string): void => store.set(KEYS.locale, locale),
  isOnboardingDone: (): boolean => store.getBoolean(KEYS.onboardingDone) ?? false,
  setOnboardingDone: (): void => store.set(KEYS.onboardingDone, true),
  isVoiceOn: (): boolean => store.getBoolean(KEYS.voice) ?? true,
  setVoiceOn: (on: boolean): void => store.set(KEYS.voice, on),
  isHapticsOn: (): boolean => store.getBoolean(KEYS.haptics) ?? true,
  setHapticsOn: (on: boolean): void => store.set(KEYS.haptics, on),
  clearAll: (): void => store.clearAll(),
};
