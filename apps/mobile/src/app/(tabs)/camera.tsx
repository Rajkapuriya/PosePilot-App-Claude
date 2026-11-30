import { useTranslation } from 'react-i18next';

import { EmptyState, Screen } from '@/components';

/**
 * Guided camera lands in Phase 3 (VisionCamera + on-device pose estimation).
 * Camera permission is deliberately NOT requested yet.
 */
export default function CameraScreen() {
  const { t } = useTranslation();
  return (
    <Screen>
      <EmptyState title={t('placeholders.cameraTitle')} body={t('placeholders.cameraBody')} />
    </Screen>
  );
}
