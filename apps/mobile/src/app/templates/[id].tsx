/** Library pose: figure, authored guidance, save, and "try it" (compare with your photo). */
import { router, useLocalSearchParams } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';

import { AppText, Banner, Button, Card, ErrorState, LoadingState, PoseFigure, Screen } from '@/components';
import { useCreateCaptureMutation, useSetTemplateFavoriteMutation, useTemplateQuery } from '@/features/studio/studioApi';
import { UploadControls } from '@/features/studio/UploadControls';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import { useTheme } from '@/theme';

interface Guidance {
  subject_steps?: string[];
  photographer_tip?: string;
  common_mistakes?: string[];
}

export default function TemplateScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useTranslation();
  const { spacing } = useTheme();
  const errorMessage = useErrorMessage();
  const template = useTemplateQuery(id);
  const [setFavorite, favoriteState] = useSetTemplateFavoriteMutation();
  const [createCapture, captureState] = useCreateCaptureMutation();

  if (template.isLoading) return <Screen><LoadingState /></Screen>;
  if (!template.data) return <Screen><ErrorState error={template.error} onRetry={template.refetch} /></Screen>;
  const p = template.data;
  const guidance = p.guidance as Guidance;

  return (
    <Screen>
      <View style={{ alignItems: 'center' }}>
        <PoseFigure keypoints={p.target_keypoints} width={240} height={p.orientation === 'landscape' ? 180 : 320} />
      </View>
      <AppText variant="title">{p.title}</AppText>
      <AppText tone="secondary">{p.description}</AppText>
      <AppText variant="caption" tone="secondary">
        {[
          t(`studio.difficulties.${p.difficulty}`),
          t(`library.postures.${p.posture}`),
          t('library.people', { count: p.participants_max }),
          t('pose.setupTime', { minutes: p.setup_minutes }),
        ].join(' · ')}
      </AppText>
      <Button
        variant="secondary"
        label={p.is_favorite ? t('pose.unsave') : t('pose.save')}
        loading={favoriteState.isLoading}
        onPress={() => void setFavorite({ templateId: p.id, on: !p.is_favorite })}
      />
      <Card>
        <AppText variant="label">{t('pose.subjectTab')}</AppText>
        {(guidance.subject_steps ?? []).map((step, i) => (
          <AppText key={i}>{`${i + 1}. ${step}`}</AppText>
        ))}
        {guidance.photographer_tip ? (
          <>
            <AppText variant="label">{t('pose.photographerTab')}</AppText>
            <AppText>{guidance.photographer_tip}</AppText>
          </>
        ) : null}
        {(guidance.common_mistakes ?? []).map((m, i) => (
          <AppText key={`m${i}`} tone="secondary">{`✗ ${m}`}</AppText>
        ))}
      </Card>
      <AppText variant="caption" tone="secondary">{t('library.englishOnly')}</AppText>

      <Button
        label={t('camera.startGuided')}
        onPress={() => router.push({ pathname: '/guided/[slug]', params: { slug: p.slug, templateId: p.id } })}
      />

      <Card>
        <AppText variant="headline">{t('library.tryTitle')}</AppText>
        <AppText tone="secondary">{t('library.tryBody')}</AppText>
        <UploadControls
          kind="capture"
          onUploaded={async (media) => {
            const capture = await createCapture({ media_id: media.id, template_id: p.id, capture_mode: 'upload' }).unwrap();
            router.push({ pathname: '/captures/[id]', params: { id: capture.id } });
          }}
        />
        {captureState.error ? <Banner kind="error" message={errorMessage(captureState.error)} /> : null}
      </Card>
      <View style={{ height: spacing.lg }} />
    </Screen>
  );
}
