import { Pressable } from 'react-native';

import { useTheme } from '@/theme';

import { AppText } from './AppText';

export interface ChipProps {
  label: string;
  selected: boolean;
  onPress(): void;
  testID?: string;
}

/** Toggle chip; selection is shown with a check mark as well as colour. */
export function Chip({ label, selected, onPress, testID }: ChipProps) {
  const { colors, radii, spacing, minTouchTarget } = useTheme();
  return (
    <Pressable
      testID={testID}
      accessibilityRole="checkbox"
      accessibilityState={{ checked: selected }}
      accessibilityLabel={label}
      onPress={onPress}
      style={{
        minHeight: minTouchTarget,
        justifyContent: 'center',
        paddingHorizontal: spacing.md,
        borderRadius: radii.full,
        borderWidth: 1,
        borderColor: selected ? colors.accent : colors.border,
        backgroundColor: selected ? colors.accent : colors.bgElevated,
      }}
    >
      <AppText variant="label" tone={selected ? 'onAccent' : 'primary'}>
        {selected ? `✓ ${label}` : label}
      </AppText>
    </Pressable>
  );
}
