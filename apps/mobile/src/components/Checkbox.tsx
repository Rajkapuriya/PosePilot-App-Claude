import { Pressable, StyleSheet, View } from 'react-native';

import { useTheme } from '@/theme';

import { AppText } from './AppText';

export interface CheckboxProps {
  label: string;
  checked: boolean;
  onChange(next: boolean): void;
  error?: string;
  testID?: string;
}

export function Checkbox({ label, checked, onChange, error, testID }: CheckboxProps) {
  const { colors, radii, spacing, minTouchTarget } = useTheme();
  return (
    <View style={{ gap: spacing.xxs }}>
      <Pressable
        testID={testID}
        accessibilityRole="checkbox"
        accessibilityLabel={label}
        accessibilityState={{ checked }}
        onPress={() => onChange(!checked)}
        style={[styles.row, { minHeight: minTouchTarget, gap: spacing.sm }]}
      >
        <View
          style={[
            styles.box,
            {
              borderRadius: radii.sm,
              borderColor: error ? colors.error : checked ? colors.accent : colors.border,
              backgroundColor: checked ? colors.accent : 'transparent',
            },
          ]}
        >
          {checked ? <AppText tone="onAccent">✓</AppText> : null}
        </View>
        <AppText style={styles.label}>{label}</AppText>
      </Pressable>
      {error ? (
        <AppText variant="caption" tone="error" accessibilityRole="alert">
          {`⚠ ${error}`}
        </AppText>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center' },
  box: { width: 24, height: 24, borderWidth: 2, alignItems: 'center', justifyContent: 'center' },
  label: { flex: 1 },
});
