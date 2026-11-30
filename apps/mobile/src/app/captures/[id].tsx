/** AI preview vs your real photo, clearly labelled, with a quick self-rating. */
import { router, useLocalSearchParams } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';

import { AIBadge, AppText, Banner, Button, Chip, ErrorState, LoadingState, RemoteImage, Screen } from '@/components';
import { useCaptureFeedbackMutation, useCaptureQuery, useDeleteCaptureMutation } from '@/features/studio/studioApi';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import { useTheme } from '@/theme';

export default function CaptureScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useTranslation();
  const { spacing } = useTheme();
  const errorMessage = useErrorMessage();
  const capture = useCaptureQuery(id);
  const [feedback, feedbackState] = useCaptureFeedbackMutation();
  const [remove, removeState] = useDeleteCaptureMutation();

  if (capture.isLoading) return <Screen><LoadingState /></Screen>;
  if (!capture.data) return <Screen><ErrorState error={capture.error} onRetry={capture.refetch} /></Screen>;
  const c = capture.data;

  return (
    <Screen>
      <AppText variant="title">{c.compare_title ?? t('capture.title')}</AppText>
      <View style={{ flexDirection: 'row', gap: spacing.sm }}>
        {c.compare_preview ? (
          <View style={{ flex: 1, gap: spacing.xxs }}>
            <AppText variant="label">{t('capture.aiLabel')}</AppText>
            <RemoteImage image={c.compare_preview} label={t('capture.aiLabel')}>
              <AIBadge mock={c.compare_is_mock} />
            </RemoteImage>
          </View>
        ) : null}
        <View style={{ flex: 1, gap: spacing.xxs }}>
          <AppText variant="label">{t('capture.realLabel')}</AppText>
          <RemoteImage image={c.photo} label={t('capture.realLabel')} />
        </View>
      </View>
      {(c.photo.quality_hints ?? []).length ? (
        <View style={{ gap: spacing.xs }}>
          <AppText variant="label">{t('capture.tips')}</AppText>
          {(c.photo.quality_hints ?? []).map((hint) => (
            <Banner key={hint} kind="info" message={t(`hints.${hint}`, { defaultValue: t('hints.generic') })} />
          ))}
        </View>
      ) : null}

      <AppText variant="headline">{t('capture.rateTitle')}</AppText>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs }}>
        {[1, 2, 3, 4, 5].map((n) => (
          <Chip
            key={n}
            label={t('capture.stars', { count: n })}
            selected={c.user_rating === n}
            onPress={() => void feedback({ captureId: c.id, rating: n })}
          />
        ))}
      </View>
      <View style={{ flexDirection: 'row', gap: spacing.xs }}>
        <Chip
          label={t('capture.nailedIt')}
          selected={c.success === true}
          onPress={() => void feedback({ captureId: c.id, success: true })}
        />
        <Chip
          label={t('capture.tryAgain')}
          selected={c.success === false}
          onPress={() => void feedback({ captureId: c.id, success: false })}
        />
      </View>
      {feedbackState.error ? <Banner kind="error" message={errorMessage(feedbackState.error)} /> : null}

      <Button
        variant="destructive"
        label={t('capture.delete')}
        loading={removeState.isLoading}
        onPress={() =>
          void remove(c.id)
            .unwrap()
            .then(() => router.back())
            .catch(() => undefined)
        }
      />
      {removeState.error ? <Banner kind="error" message={errorMessage(removeState.error)} /> : null}
    </Screen>
  );
}
