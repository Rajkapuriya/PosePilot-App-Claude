import { ActivityIndicator, Pressable, StyleSheet, View, type PressableProps } from 'react-native';

import { useTheme } from '@/theme';

import { AppText } from './AppText';

export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'destructive';

export interface ButtonProps extends Omit<PressableProps, 'children' | 'style'> {
  label: string;
  variant?: ButtonVariant;
  loading?: boolean;
  testID?: string;
}

export function Button({ label, variant = 'primary', loading = false, disabled, ...rest }: ButtonProps) {
  const { colors, radii, spacing, minTouchTarget } = useTheme();
  const isDisabled = disabled || loading;
  const palette = {
    primary: { bg: colors.accent, fg: 'onAccent' as const, border: colors.accent },
    secondary: { bg: colors.bgElevated, fg: 'primary' as const, border: colors.border },
    ghost: { bg: 'transparent', fg: 'accent' as const, border: 'transparent' },
    destructive: { bg: colors.error, fg: 'onAccent' as const, border: colors.error },
  }[variant];

  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: !!isDisabled, busy: loading }}
      disabled={isDisabled}
      style={({ pressed }) => [
        styles.base,
        {
          minHeight: minTouchTarget,
          borderRadius: radii.md,
          paddingHorizontal: spacing.lg,
          backgroundColor: palette.bg,
          borderColor: palette.border,
          opacity: isDisabled ? 0.5 : pressed ? 0.85 : 1,
        },
      ]}
      {...rest}
    >
      <View style={styles.row}>
        {loading ? <ActivityIndicator color={colors.textOnAccent} style={{ marginRight: spacing.xs }} /> : null}
        <AppText variant="label" tone={palette.fg}>
          {label}
        </AppText>
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: { alignItems: 'center', justifyContent: 'center', borderWidth: 1 },
  row: { flexDirection: 'row', alignItems: 'center' },
});
