/** Permission gate → guided camera → review. Camera permission is requested only here, on tap. */
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Linking } from 'react-native';
import { useCameraPermission } from 'react-native-vision-camera';

import { AppText, Banner, Button, EmptyState, Screen } from '@/components';
import { CaptureReview, discardPhoto, type TakenPhoto } from '@/features/camera/CaptureReview';
import { GuidedCamera } from '@/features/camera/GuidedCamera';
import { offlinePose } from '@/features/camera/offlinePoses';

export default function GuidedScreen() {
  const { slug, poseId, templateId } = useLocalSearchParams<{
    slug: string;
    poseId?: string;
    templateId?: string;
  }>();
  const { t } = useTranslation();
  const permission = useCameraPermission();
  const [photo, setPhoto] = useState<TakenPhoto | null>(null);
  const pose = offlinePose(slug);

  // Leaving the screen with an unsaved photo must not leave the temporary file behind.
  const pending = useRef<string | null>(null);
  useEffect(() => {
    pending.current = photo?.uri ?? null;
  }, [photo]);
  useEffect(
    () => () => {
      if (pending.current) discardPhoto(pending.current);
    },
    [],
  );

  if (!pose) {
    return (
      <Screen>
        <EmptyState title={t('camera.unknownPoseTitle')} body={t('camera.unknownPoseBody')} />
        <Button label={t('common.back')} onPress={() => router.back()} />
      </Screen>
    );
  }

  if (!permission.hasPermission) {
    return (
      <Screen>
        <AppText variant="title">{t('camera.permissionTitle')}</AppText>
        <AppText tone="secondary">{t('camera.permissionBody')}</AppText>
        <Banner kind="info" message={t('camera.privacy')} />
        {permission.canRequestPermission ? (
          <Button
            testID="allow-camera"
            label={t('camera.allow')}
            onPress={() => void permission.requestPermission()}
          />
        ) : (
          <>
            <Banner kind="warning" message={t('upload.cameraDenied')} />
            <Button label={t('upload.openSettings')} onPress={() => void Linking.openSettings()} />
          </>
        )}
        <Button variant="ghost" label={t('common.back')} onPress={() => router.back()} />
      </Screen>
    );
  }

  if (photo) {
    return (
      <CaptureReview
        photo={photo}
        poseId={poseId}
        templateId={templateId}
        onRetake={() => setPhoto(null)}
      />
    );
  }
  return <GuidedCamera pose={pose} onPhoto={setPhoto} />;
}
