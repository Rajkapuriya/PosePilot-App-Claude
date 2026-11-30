import { router } from 'expo-router';
import { useTranslation } from 'react-i18next';

import { AppText, Button, Screen } from '@/components';
import { env } from '@/config/env';
import { preferences } from '@/services/storage/preferences';

export default function WelcomeScreen() {
  const { t } = useTranslation();
  return (
    <Screen
      footer={
        <>
          <Button
            testID="welcome-get-started"
            label={t('welcome.getStarted')}
            onPress={() => router.push(preferences.isOnboardingDone() ? '/register' : '/onboarding')}
          />
          <Button variant="secondary" label={t('welcome.haveAccount')} onPress={() => router.push('/login')} />
        </>
      }
    >
      <AppText variant="display">{env.appName}</AppText>
      <AppText variant="headline" tone="accent">
        {t('welcome.tagline')}
      </AppText>
      <AppText tone="secondary">{t('welcome.body')}</AppText>
    </Screen>
  );
}
