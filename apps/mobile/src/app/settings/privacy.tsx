import { router } from 'expo-router';
import { useTranslation } from 'react-i18next';

import { AppText, Screen } from '@/components';
import { ConsentForm } from '@/features/privacy/ConsentForm';

export default function PrivacySettingsScreen() {
  const { t } = useTranslation();
  return (
    <Screen>
      <AppText variant="title">{t('consent.title')}</AppText>
      <AppText tone="secondary">{t('consent.body')}</AppText>
      <ConsentForm onSaved={() => router.back()} />
    </Screen>
  );
}
