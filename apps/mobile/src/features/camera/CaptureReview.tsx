import { File } from 'expo-file-system';
import { Image } from 'expo-image';
import * as MediaLibrary from 'expo-media-library';
import { router } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { AppText, Banner, Button, Screen } from '@/components';
import { prepareImage, uploadWithStore } from '@/features/media/mediaApi';
import { useCreateCaptureMutation } from '@/features/studio/studioApi';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import type { CaptureIn } from '@/services/api/types';
import { useAppDispatch } from '@/store';

export interface TakenPhoto {
  uri: string;
  mode: NonNullable<CaptureIn['capture_mode']>;
  alignment: CaptureIn['alignment'];
}

/** The camera writes to a temporary file; remove it once the user is done with it. */
export function discardPhoto(uri: string): void {
  try {
    new File(uri).delete();
  } catch {
    // Already gone, or the OS will clear the cache.
  }
}

/** Retake, keep (private upload + comparison) or save to the phone. Nothing is saved by default. */
export function CaptureReview({
  photo,
  poseId,
  templateId,
  onRetake,
}: {
  photo: TakenPhoto;
  poseId?: string;
  templateId?: string;
  onRetake(): void;
}) {
  const { t } = useTranslation();
  const errorMessage = useErrorMessage();
  const dispatch = useAppDispatch();
  const [createCapture] = useCreateCaptureMutation();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [phone, setPhone] = useState<'idle' | 'saved' | 'denied' | 'failed'>('idle');

  const keep = async () => {
    setBusy(true);
    setError(null);
    try {
      const media = await uploadWithStore(dispatch, 'capture', await prepareImage(photo.uri));
      const capture = await createCapture({
        media_id: media.id,
        generated_pose_id: poseId,
        template_id: templateId,
        capture_mode: photo.mode,
        alignment: photo.alignment,
      }).unwrap();
      discardPhoto(photo.uri);
      router.replace({ pathname: '/captures/[id]', params: { id: capture.id } });
    } catch (e) {
      setError(e);
      setBusy(false);
    }
  };

  const saveToPhone = async () => {
    try {
      const permission = await MediaLibrary.requestPermissionsAsync(true, []);
      if (!permission.granted) {
        setPhone('denied');
        return;
      }
      await MediaLibrary.Asset.create(photo.uri);
      setPhone('saved');
    } catch {
      setPhone('failed');
    }
  };

  return (
    <Screen>
      <AppText variant="title">{t('camera.reviewTitle')}</AppText>
      <Image
        source={{ uri: photo.uri }}
        cachePolicy="none"
        contentFit="contain"
        accessibilityLabel={t('capture.realLabel')}
        style={{ width: '100%', aspectRatio: 3 / 4 }}
      />
      {photo.alignment ? (
        <AppText tone="secondary">{t('camera.matchLine', { score: photo.alignment.score })}</AppText>
      ) : null}
      {error ? <Banner kind="error" message={errorMessage(error)} /> : null}
      {phone === 'saved' ? <Banner kind="success" message={t('camera.savedToPhone')} /> : null}
      {phone === 'denied' ? <Banner kind="warning" message={t('camera.saveDenied')} /> : null}
      {phone === 'failed' ? <Banner kind="error" message={t('errors.generic')} /> : null}
      <Button testID="keep" label={t('camera.keep')} loading={busy} onPress={() => void keep()} />
      <Button
        variant="secondary"
        label={t('camera.saveToPhone')}
        disabled={phone === 'saved'}
        onPress={() => void saveToPhone()}
      />
      <Button
        variant="ghost"
        label={t('camera.retake')}
        disabled={busy}
        onPress={() => {
          discardPhoto(photo.uri);
          onRetake();
        }}
      />
      <AppText variant="caption" tone="secondary">{t('camera.keepNote')}</AppText>
    </Screen>
  );
}
