/** Pose detail: labelled preview, structured instructions, save, regenerate, compare. */
import { router, useLocalSearchParams } from 'expo-router';
import { useRef } from 'react';
import { useTranslation } from 'react-i18next';

import {
  AIBadge,
  AppText,
  Banner,
  Button,
  Card,
  ErrorState,
  LoadingState,
  RemoteImage,
  Screen,
} from '@/components';
import { newIdempotencyKey } from '@/features/studio/idempotency';
import { InstructionsView } from '@/features/studio/InstructionsView';
import {
  useCreateCaptureMutation,
  usePoseQuery,
  useRegeneratePoseMutation,
  useSetPoseFavoriteMutation,
} from '@/features/studio/studioApi';
import { UploadControls } from '@/features/studio/UploadControls';
import { useErrorMessage } from '@/hooks/useErrorMessage';

export default function PoseScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useTranslation();
  const errorMessage = useErrorMessage();
  const pose = usePoseQuery(id);
  const [setFavorite, favoriteState] = useSetPoseFavoriteMutation();
  const [regenerate, regenerateState] = useRegeneratePoseMutation();
  const [createCapture, captureState] = useCreateCaptureMutation();
  const regenKey = useRef<string | null>(null);

  if (pose.isLoading) return <Screen><LoadingState /></Screen>;
  if (!pose.data) return <Screen><ErrorState error={pose.error} onRetry={pose.refetch} /></Screen>;
  const p = pose.data;
  const title = p.title ?? t('pose.untitled');

  const onRegenerate = async () => {
    regenKey.current ??= newIdempotencyKey();
    try {
      const job = await regenerate({ poseId: p.id, idempotencyKey: regenKey.current }).unwrap();
      regenKey.current = null;
      router.push({ pathname: '/jobs/[id]', params: { id: job.id } });
    } catch {
      // Shown from mutation state; key reused on retry.
    }
  };

  return (
    <Screen>
      <RemoteImage image={p.preview} label={t('pose.previewA11y', { title })}>
        <AIBadge mock={p.is_mock} />
      </RemoteImage>
      <AppText variant="title">{title}</AppText>
      <AppText variant="caption" tone="secondary">{t('pose.previewDisclaimer')}</AppText>
      <Button
        variant="secondary"
        label={p.is_favorite ? t('pose.unsave') : t('pose.save')}
        loading={favoriteState.isLoading}
        onPress={() => void setFavorite({ poseId: p.id, on: !p.is_favorite })}
      />
      {p.instructions ? <InstructionsView instructions={p.instructions} /> : null}

      {p.template ? (
        <Button
          label={t('camera.startGuided')}
          onPress={() =>
            router.push({ pathname: '/guided/[slug]', params: { slug: p.template?.slug ?? '', poseId: p.id } })
          }
        />
      ) : null}

      <Card>
        <AppText variant="headline">{t('pose.compareTitle')}</AppText>
        <AppText tone="secondary">{t('pose.compareBody')}</AppText>
        <UploadControls
          kind="capture"
          onUploaded={async (media) => {
            const capture = await createCapture({
              media_id: media.id,
              generated_pose_id: p.id,
              capture_mode: 'upload',
            }).unwrap();
            router.push({ pathname: '/captures/[id]', params: { id: capture.id } });
          }}
        />
        {captureState.error ? <Banner kind="error" message={errorMessage(captureState.error)} /> : null}
      </Card>

      <Button
        variant="ghost"
        label={t('pose.regenerate')}
        loading={regenerateState.isLoading}
        onPress={() => void onRegenerate()}
      />
      {regenerateState.error ? <Banner kind="error" message={errorMessage(regenerateState.error)} /> : null}
    </Screen>
  );
}
