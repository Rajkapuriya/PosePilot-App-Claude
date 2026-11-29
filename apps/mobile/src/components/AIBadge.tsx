import { useTranslation } from 'react-i18next';
import { View } from 'react-native';

import { useTheme } from '@/theme';

import { AppText } from './AppText';

/** Persistent label on every generated image. Mock output is labelled as such. */
export function AIBadge({ mock }: { mock: boolean }) {
  const { t } = useTranslation();
  const { colors, radii, spacing } = useTheme();
  return (
    <View
      style={{
        position: 'absolute',
        top: spacing.xs,
        left: spacing.xs,
        paddingHorizontal: spacing.xs,
        paddingVertical: 2,
        borderRadius: radii.sm,
        backgroundColor: mock ? colors.warning : colors.bgPrimary,
      }}
    >
      <AppText variant="caption" style={{ color: mock ? '#000000' : colors.textPrimary, fontWeight: '700' }}>
        {mock ? t('studio.mockBadge') : t('studio.aiBadge')}
      </AppText>
    </View>
  );
}
