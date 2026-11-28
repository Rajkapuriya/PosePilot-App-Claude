import { Text, type TextProps } from 'react-native';

import { useTheme } from '@/theme';

type Variant = 'display' | 'title' | 'headline' | 'body' | 'label' | 'caption';
type Tone = 'primary' | 'secondary' | 'accent' | 'error' | 'success' | 'onAccent';

export interface AppTextProps extends TextProps {
  variant?: Variant;
  tone?: Tone;
}

/** Text with design-system typography. Supports Dynamic Type up to 200%. */
export function AppText({ variant = 'body', tone = 'primary', style, ...rest }: AppTextProps) {
  const { colors, typography } = useTheme();
  const color = {
    primary: colors.textPrimary,
    secondary: colors.textSecondary,
    accent: colors.accentSecondary,
    error: colors.error,
    success: colors.success,
    onAccent: colors.textOnAccent,
  }[tone];
  const isHeading = variant === 'display' || variant === 'title' || variant === 'headline';
  return (
    <Text
      accessibilityRole={isHeading ? 'header' : undefined}
      maxFontSizeMultiplier={2}
      style={[typography[variant], { color }, style]}
      {...rest}
    />
  );
}
