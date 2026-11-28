import { forwardRef, type ComponentRef } from 'react';
import { StyleSheet, TextInput, View, type TextInputProps } from 'react-native';

import { useTheme } from '@/theme';

import { AppText } from './AppText';

export interface TextFieldProps extends TextInputProps {
  label: string;
  hint?: string;
  error?: string;
}

export const TextField = forwardRef<ComponentRef<typeof TextInput>, TextFieldProps>(function TextField(
  { label, hint, error, style, ...rest },
  ref,
) {
  const { colors, radii, spacing, typography, minTouchTarget } = useTheme();
  return (
    <View style={{ gap: spacing.xxs }}>
      <AppText variant="label">{label}</AppText>
      <TextInput
        ref={ref}
        accessibilityLabel={label}
        accessibilityHint={hint}
        aria-invalid={!!error}
        placeholderTextColor={colors.textSecondary}
        maxFontSizeMultiplier={2}
        style={[
          styles.input,
          typography.body,
          {
            minHeight: minTouchTarget,
            borderRadius: radii.md,
            paddingHorizontal: spacing.md,
            color: colors.textPrimary,
            backgroundColor: colors.bgSecondary,
            borderColor: error ? colors.error : colors.border,
          },
          style,
        ]}
        {...rest}
      />
      {hint && !error ? (
        <AppText variant="caption" tone="secondary">
          {hint}
        </AppText>
      ) : null}
      {error ? (
        // Prefixed icon + text so the error is not conveyed by colour alone.
        <AppText variant="caption" tone="error" accessibilityLiveRegion="polite" accessibilityRole="alert">
          {`⚠ ${error}`}
        </AppText>
      ) : null}
    </View>
  );
});

const styles = StyleSheet.create({ input: { borderWidth: 1 } });
