/** Generation progress: real server stages, per-pose tiles filling in, cancel, partial results. */
import { router, useLocalSearchParams } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { Pressable, View } from 'react-native';

import { AIBadge, AppText, Banner, Button, ErrorState, LoadingState, RemoteImage, Screen } from '@/components';
import { isTerminal, outcome, pollInterval, progressSteps } from '@/features/studio/jobProgress';
import { studioApi, useCancelJobMutation, useJobQuery } from '@/features/studio/studioApi';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import { useTheme } from '@/theme';

const STEP_ICON = { done: '✓', active: '●', pending: '○' } as const;

export default function JobScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useTranslation();
  const { colors, spacing } = useTheme();
  const errorMessage = useErrorMessage();
  const cached = studioApi.endpoints.job.useQueryState(id);
  const job = useJobQuery(id, { pollingInterval: pollInterval(cached.data) });
  const [cancel, cancelState] = useCancelJobMutation();

  if (job.isLoading) return <Screen><LoadingState /></Screen>;
  if (!job.data) return <Screen><ErrorState error={job.error} onRetry={job.refetch} /></Screen>;
  const data = job.data;
  const result = outcome(data);
  const running = !isTerminal(data.status);

  return (
    <Screen>
      <AppText variant="title">{t('job.title')}</AppText>
      {data.is_mock ? <Banner kind="warning" message={t('studio.mockNotice')} /> : null}

      <View accessibilityLiveRegion="polite" style={{ gap: spacing.xs }}>
        {progressSteps(data).map((step) => (
          <AppText key={step.key} tone={step.state === 'pending' ? 'secondary' : 'primary'}>
            {`${STEP_ICON[step.state]} ${t(`job.steps.${step.key}`)}`}
            {step.key === 'rendering' && step.state === 'active'
              ? ` (${data.delivered_count + data.failed_count}/${data.requested_count})`
              : ''}
          </AppText>
        ))}
      </View>

      {result === 'success' ? <Banner kind="success" message={t('job.success')} /> : null}
      {result === 'partial' ? (
        <Banner kind="warning" message={t('job.partial', { count: data.credits.refunded })} />
      ) : null}
      {result === 'failed' ? <Banner kind="error" message={t('job.failed')} /> : null}
      {result === 'cancelled' ? <Banner kind="info" message={t('job.cancelled', { count: data.credits.refunded })} /> : null}
      {running ? <AppText tone="secondary">{t('job.keepGoing')}</AppText> : null}

      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm }}>
        {data.poses.map((pose) => {
          const label = pose.title ?? t('job.poseN', { n: pose.position + 1 });
          const delivered = pose.status === 'delivered';
          return (
            <Pressable
              key={pose.id}
              disabled={!delivered}
              accessibilityRole="button"
              accessibilityState={{ disabled: !delivered }}
              accessibilityLabel={`${label}: ${t(`job.poseStatus.${pose.status}`)}`}
              onPress={() => router.push({ pathname: '/poses/[id]', params: { id: pose.id } })}
              style={{ width: '48%', gap: spacing.xxs }}
            >
              <RemoteImage image={pose.preview} label={label}>
                {delivered ? <AIBadge mock={pose.is_mock} /> : null}
              </RemoteImage>
              <AppText variant="caption" numberOfLines={1}>{label}</AppText>
              <AppText variant="caption" tone={pose.status === 'failed' ? 'error' : 'secondary'}>
                {t(`job.poseStatus.${pose.status}`)}
              </AppText>
            </Pressable>
          );
        })}
      </View>

      {running ? (
        <Button
          variant="destructive"
          label={t('job.cancel')}
          loading={cancelState.isLoading}
          disabled={data.cancel_requested}
          onPress={() => void cancel(data.id)}
        />
      ) : (
        <Button label={t('job.done')} onPress={() => router.replace('/(tabs)/collections')} />
      )}
      {cancelState.error ? <Banner kind="error" message={errorMessage(cancelState.error)} /> : null}
      {data.cancel_requested && running ? <AppText tone="secondary">{t('job.cancelling')}</AppText> : null}
      <View style={{ height: 1, backgroundColor: colors.border }} />
      <AppText variant="caption" tone="secondary">
        {t('job.creditsLine', data.credits)}
      </AppText>
    </Screen>
  );
}
