import { router } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';

import { AppText, Banner, Button, Card, CreditPill, ErrorState, LoadingState, RemoteImage, Screen } from '@/components';
import { useMeQuery, useResendVerificationMutation } from '@/features/auth/authApi';
import { usePhotoshootsQuery } from '@/features/studio/studioApi';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import { useAppSelector } from '@/store';
import { useTheme } from '@/theme';

export default function HomeScreen() {
  const { t } = useTranslation();
  const { spacing } = useTheme();
  const errorMessage = useErrorMessage();
  const cached = useAppSelector((s) => s.auth.user);
  const me = useMeQuery();
  const user = me.data ?? cached;
  const [resend, resendState] = useResendVerificationMutation();
  const shoots = usePhotoshootsQuery();
  const name = user?.profile?.display_name;
  const recent = (shoots.data?.items ?? []).slice(0, 5);

  return (
    <Screen>
      <AppText variant="title">{name ? t('home.greeting', { name }) : t('home.greetingNoName')}</AppText>
      <CreditPill />

      {user && user.email && !user.email_verified ? (
        <>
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

      <Button testID="start-photoshoot" label={t('home.startPhotoshoot')} onPress={() => router.push('/studio/new')} />
      <View style={{ flexDirection: 'row', gap: spacing.sm }}>
        <View style={{ flex: 1 }}>
          <Button variant="secondary" label={t('home.myPhotos')} onPress={() => router.push('/references')} />
        </View>
        <View style={{ flex: 1 }}>
          <Button variant="secondary" label={t('home.browsePoses')} onPress={() => router.push('/(tabs)/explore')} />
        </View>
      </View>

      <AppText variant="headline">{t('home.recent')}</AppText>
      {shoots.isLoading ? <LoadingState /> : null}
      {shoots.error ? <ErrorState error={shoots.error} onRetry={shoots.refetch} /> : null}
      {shoots.data && recent.length === 0 ? (
        <Card>
          <AppText variant="label">{t('home.firstRunTitle')}</AppText>
          <AppText tone="secondary">{`1. ${t('home.step1')}`}</AppText>
          <AppText tone="secondary">{`2. ${t('home.step2')}`}</AppText>
          <AppText tone="secondary">{`3. ${t('home.step3')}`}</AppText>
        </Card>
      ) : null}
      {recent.map((shoot) => {
        const job = shoot.latest_job;
        return (
          <Card
            key={shoot.id}
            accessibilityLabel={t('home.shootA11y', { style: t(`styles.${shoot.style}`) })}
            onPress={job ? () => router.push({ pathname: '/jobs/[id]', params: { id: job.id } }) : undefined}
          >
            <View style={{ flexDirection: 'row', gap: spacing.sm, alignItems: 'center' }}>
              <RemoteImage image={shoot.cover} label={t(`styles.${shoot.style}`)} width={64} aspectRatio={1} />
              <View style={{ flex: 1 }}>
                <AppText variant="label">{t(`styles.${shoot.style}`)}</AppText>
                <AppText variant="caption" tone="secondary">
                  {job
                    ? t('home.shootStatus', {
                        status: t(`job.status.${job.status}`),
                        delivered: job.delivered_count,
                        total: job.requested_count,
                      })
                    : t('home.notGenerated')}
                </AppText>
              </View>
            </View>
          </Card>
        );
      })}
    </Screen>
  );
}
