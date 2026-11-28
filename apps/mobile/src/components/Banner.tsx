import { View } from 'react-native';

import { useTheme } from '@/theme';

import { AppText } from './AppText';

type Kind = 'error' | 'success' | 'info' | 'warning';

const ICON: Record<Kind, string> = { error: '⚠', success: '✓', info: 'ℹ', warning: '!' };

export function Banner({ kind, message, testID }: { kind: Kind; message: string; testID?: string }) {
  const { colors, radii, spacing } = useTheme();
  const accent = { error: colors.error, success: colors.success, info: colors.accentSecondary, warning: colors.warning }[
    kind
  ];
  return (
    <View
      testID={testID}
      accessibilityRole={kind === 'error' ? 'alert' : 'text'}
      accessibilityLiveRegion="polite"
      style={{
        flexDirection: 'row',
        gap: spacing.xs,
        padding: spacing.md,
        borderRadius: radii.md,
        borderLeftWidth: 4,
        borderLeftColor: accent,
        backgroundColor: colors.bgElevated,
      }}
    >
      <AppText style={{ color: accent }} importantForAccessibility="no">
        {ICON[kind]}
      </AppText>
      <AppText style={{ flex: 1 }}>{message}</AppText>
    </View>
  );
}
