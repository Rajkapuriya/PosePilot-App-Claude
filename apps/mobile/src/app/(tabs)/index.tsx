import { useTranslation } from 'react-i18next';

import { AppText, Banner, Button, Screen } from '@/components';
import { useMeQuery, useResendVerificationMutation } from '@/features/auth/authApi';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import { useAppSelector } from '@/store';

export default function HomeScreen() {
  const { t } = useTranslation();
  const errorMessage = useErrorMessage();
  const cached = useAppSelector((s) => s.auth.user);
  const me = useMeQuery();
  const user = me.data ?? cached;
  const [resend, resendState] = useResendVerificationMutation();
  const name = user?.profile?.display_name;

  return (
    <Screen>
      <AppText variant="title">{name ? t('home.greeting', { name }) : t('home.greetingNoName')}</AppText>

      {user && user.email && !user.email_verified ? (
        <>
          <AppText variant="headline">{t('home.firstRunTitle')}</AppText>
          <Banner kind="info" message={t('home.verifyEmail')} />
          {resendState.isSuccess ? <Banner kind="success" message={t('home.verificationSent')} /> : null}
          {resendState.error ? <Banner kind="error" message={errorMessage(resendState.error)} /> : null}
          <Button
            variant="secondary"
            label={t('home.resendVerification')}
            loading={resendState.isLoading}
            disabled={resendState.isSuccess}
            onPress={() => resend()}
          />
        </>
      ) : null}

      <AppText tone="secondary">{t('home.comingNext')}</AppText>
    </Screen>
  );
}
