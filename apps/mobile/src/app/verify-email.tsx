import { router, useLocalSearchParams } from 'expo-router';
import { useEffect } from 'react';
import { ActivityIndicator } from 'react-native';
import { useTranslation } from 'react-i18next';

import { AppText, Banner, Button, Screen } from '@/components';
import { useVerifyEmailMutation } from '@/features/auth/authApi';

/** Deep link: posepilot://verify-email?token=… */
export default function VerifyEmailScreen() {
  const { t } = useTranslation();
  const { token } = useLocalSearchParams<{ token?: string }>();
  const [verify, { isUninitialized, isLoading, isSuccess, isError }] = useVerifyEmailMutation();

  useEffect(() => {
    if (token) void verify({ token });
  }, [token, verify]);

  const failed = !token || isError;
  return (
    <Screen>
      <AppText variant="title">{t('auth.verifyTitle')}</AppText>
      {(isLoading || (isUninitialized && token)) && !failed ? (
        <ActivityIndicator accessibilityLabel={t('common.loading')} />
      ) : null}
      {isSuccess ? <Banner kind="success" message={t('auth.verifyDone')} /> : null}
      {failed ? <Banner kind="error" message={t('auth.verifyFailed')} /> : null}
      {isSuccess || failed ? <Button label={t('common.continue')} onPress={() => router.replace('/')} /> : null}
    </Screen>
  );
}
