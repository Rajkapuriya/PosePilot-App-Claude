import { useTranslation } from 'react-i18next';
import { View } from 'react-native';

import { useCreditsQuery } from '@/features/studio/studioApi';
import { useTheme } from '@/theme';

import { AppText } from './AppText';

export function CreditPill() {
  const { t } = useTranslation();
  const { colors, radii, spacing } = useTheme();
  const { data } = useCreditsQuery();
  if (!data) return null;
  return (
    <View
      accessible
      accessibilityLabel={t('studio.creditsA11y', { count: data.available })}
      style={{
        alignSelf: 'flex-start',
        paddingHorizontal: spacing.sm,
        paddingVertical: spacing.xxs,
        borderRadius: radii.full,
        borderWidth: 1,
        borderColor: colors.border,
      }}
    >
      <AppText variant="label">{t('studio.credits', { count: data.available })}</AppText>
    </View>
  );
}
