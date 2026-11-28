import { colors, minTouchTarget, radii, spacing, typography, type ColorScheme } from '@posepilot/design-tokens';
import { useColorScheme } from 'react-native';

export interface Theme {
  scheme: 'dark' | 'light';
  colors: ColorScheme;
  spacing: typeof spacing;
  radii: typeof radii;
  typography: typeof typography;
  minTouchTarget: number;
}

export function buildTheme(scheme: 'dark' | 'light'): Theme {
  return { scheme, colors: colors[scheme], spacing, radii, typography, minTouchTarget };
}

/** Follows the OS appearance; dark is the default for this camera-first product. */
export function useTheme(): Theme {
  const scheme = useColorScheme() === 'light' ? 'light' : 'dark';
  return buildTheme(scheme);
}
