import { Image } from 'expo-image';
import type { ReactNode } from 'react';
import { View, type DimensionValue } from 'react-native';

import type { SignedImage } from '@/services/api/types';
import { useTheme } from '@/theme';

import { AppText } from './AppText';

/**
 * Private image behind a short-lived signed URL. Cached in memory only (keyed by media id,
 * since the URL changes on every fetch) so personal photos don't linger in a disk cache.
 */
export function RemoteImage({
  image,
  label,
  aspectRatio = 3 / 4,
  width = '100%',
  children,
}: {
  image: SignedImage | null | undefined;
  label: string;
  aspectRatio?: number;
  width?: DimensionValue;
  children?: ReactNode;
}) {
  const { colors, radii } = useTheme();
  return (
    <View
      style={{ width, aspectRatio, borderRadius: radii.md, overflow: 'hidden', backgroundColor: colors.bgElevated }}
      accessible
      accessibilityRole="image"
      accessibilityLabel={label}
    >
      {image?.url ? (
        <Image
          source={{ uri: image.url, cacheKey: image.media_id }}
          cachePolicy="memory"
          contentFit="cover"
          style={{ width: '100%', height: '100%' }}
          transition={150}
        />
      ) : (
        <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', padding: 8 }}>
          <AppText variant="caption" tone="secondary" style={{ textAlign: 'center' }}>
            {image?.status === 'rejected' ? '⚠' : '…'}
          </AppText>
        </View>
      )}
      {children}
    </View>
  );
}
