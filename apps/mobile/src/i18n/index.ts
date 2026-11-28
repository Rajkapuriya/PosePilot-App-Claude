import { getLocales } from 'expo-localization';
import { createInstance } from 'i18next';
import { initReactI18next } from 'react-i18next';

import { preferences } from '@/services/storage/preferences';

import en from './locales/en.json';
import gu from './locales/gu.json';
import hi from './locales/hi.json';

export const SUPPORTED_LOCALES = ['en', 'hi', 'gu'] as const;
export type AppLocale = (typeof SUPPORTED_LOCALES)[number];

/** Languages planned next; RTL (Arabic) is handled via I18nManager when added. */
export const RTL_LOCALES: readonly string[] = ['ar'];

export function isSupportedLocale(value: string | null | undefined): value is AppLocale {
  return !!value && (SUPPORTED_LOCALES as readonly string[]).includes(value);
}

export function detectLocale(): AppLocale {
  const saved = preferences.getLocale();
  if (isSupportedLocale(saved)) return saved;
  for (const locale of getLocales()) {
    if (isSupportedLocale(locale.languageCode)) return locale.languageCode;
  }
  return 'en';
}

const i18n = createInstance();

void i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, hi: { translation: hi }, gu: { translation: gu } },
  lng: detectLocale(),
  fallbackLng: 'en',
  interpolation: { escapeValue: false }, // React already escapes
  returnNull: false,
});

export async function changeLocale(locale: AppLocale): Promise<void> {
  preferences.setLocale(locale);
  await i18n.changeLanguage(locale);
}

export default i18n;
