import { useTranslation } from 'react-i18next';

import { problemFromError } from '@/services/api/problem';

/** Maps an API error to a localised, user-safe message (never raw server text). */
export function useErrorMessage(): (error: unknown) => string {
  const { t, i18n } = useTranslation();
  return (error) => {
    const { code } = problemFromError(error);
    const key = `errors.${code}`;
    return i18n.exists(key) ? t(key) : t('errors.generic');
  };
}
