import { useTranslation } from 'react-i18next';

import { AppText, Button, Screen } from '@/components';
import { signOutLocally } from '@/features/auth/session';
import { ConsentForm } from '@/features/privacy/ConsentForm';
import { useAppDispatch } from '@/store';

/** Gate after sign-in: required consents must be current before entering the app. */
export default function ConsentScreen() {
  const { t } = useTranslation();
  const dispatch = useAppDispatch();
  return (
    <Screen>
      <AppText variant="title">{t('consent.title')}</AppText>
      <AppText tone="secondary">{t('consent.body')}</AppText>
      {/* On save the consents cache updates and the root gate routes to the app. */}
      <ConsentForm />
      <Button variant="ghost" label={t('profile.logout')} onPress={() => signOutLocally(dispatch)} />
    </Screen>
  );
}
