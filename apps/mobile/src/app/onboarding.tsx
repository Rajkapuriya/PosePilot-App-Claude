import { router } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { AppText, Button, Screen } from '@/components';
import { preferences } from '@/services/storage/preferences';

const STEPS = ['s1', 's2', 's3', 's4'] as const;

export default function OnboardingScreen() {
  const { t } = useTranslation();
  const [index, setIndex] = useState(0);
  const step = STEPS[index]!;
  const last = index === STEPS.length - 1;

  const finish = () => {
    preferences.setOnboardingDone();
    router.replace('/register');
  };

  return (
    <Screen
      footer={
        <>
          <Button
            testID="onboarding-next"
            label={last ? t('welcome.getStarted') : t('common.continue')}
            onPress={() => (last ? finish() : setIndex(index + 1))}
          />
          {!last ? <Button variant="ghost" label={t('common.skip')} onPress={finish} /> : null}
        </>
      }
    >
      <AppText variant="caption" tone="secondary">
        {t('onboarding.step', { current: index + 1, total: STEPS.length })}
      </AppText>
      <AppText variant="title">{t(`onboarding.${step}Title`)}</AppText>
      <AppText tone="secondary">{t(`onboarding.${step}Body`)}</AppText>
    </Screen>
  );
}
