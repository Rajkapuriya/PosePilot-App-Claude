import { useTranslation } from 'react-i18next';
import { Linking, View } from 'react-native';

import { Banner, Button } from '@/components';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import type { MediaInfo, UploadUrlRequest } from '@/services/api/types';
import { useTheme } from '@/theme';

import { useImageUpload } from './useImageUpload';

/** "Choose photo" / "Take photo" with uploading, rejected, permission-denied and error states. */
export function UploadControls({
  kind,
  onUploaded,
  disabled,
}: {
  kind: UploadUrlRequest['kind'];
  onUploaded(media: MediaInfo): void | Promise<void>;
  disabled?: boolean;
}) {
  const { t, i18n } = useTranslation();
  const errorMessage = useErrorMessage();
  const { spacing } = useTheme();
  const { upload, state } = useImageUpload(kind);
  const busy = state.kind === 'uploading';

  const run = async (source: 'library' | 'camera') => {
    const media = await upload(source);
    if (media) await onUploaded(media);
  };

  const rejectedKey = state.kind === 'rejected' ? `upload.rejected.${state.reason ?? 'unknown'}` : '';

  return (
    <View style={{ gap: spacing.sm }}>
      {busy ? <Banner kind="info" message={t('upload.uploading')} /> : null}
      {state.kind === 'rejected' ? (
        <Banner
          kind="warning"
          message={i18n.exists(rejectedKey) ? t(rejectedKey) : t('upload.rejected.unknown')}
        />
      ) : null}
      {state.kind === 'error' ? <Banner kind="error" message={errorMessage(state.error)} /> : null}
      {state.kind === 'permissionDenied' ? (
        <>
          <Banner kind="warning" message={t('upload.cameraDenied')} />
          <Button variant="ghost" label={t('upload.openSettings')} onPress={() => void Linking.openSettings()} />
        </>
      ) : null}
      <Button
        label={t('upload.choose')}
        loading={busy}
        disabled={disabled || busy}
        onPress={() => void run('library')}
      />
      <Button
        variant="secondary"
        label={t('upload.takePhoto')}
        disabled={disabled || busy}
        onPress={() => void run('camera')}
      />
    </View>
  );
}
