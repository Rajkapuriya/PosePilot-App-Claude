/**
 * PosePilot design tokens — single source of truth for mobile and admin.
 * Brand values are configurable: change them here, never inline in components.
 * Light-theme semantic colours are darkened variants so text meets WCAG AA (4.5:1).
 */

export const palette = {
  ink900: '#0B0D12',
  ink800: '#161922',
  ink700: '#1F2330',
  ink600: '#2A2F3D',
  ink300: '#A0A6B5',
  slate600: '#475467',
  slate200: '#D0D5DD',
  paper: '#F8F9FC',
  white: '#FFFFFF',
  violet500: '#7C5CFC', // brand colour: decoration only (4.38:1 with white text fails AA)
  violet550: '#6D4AF6', // filled accents in dark mode (5.30:1 with white)
  violet600: '#5B3BE8',
  violet300: '#A78BFA',
  green500: '#22C55E',
  green700: '#15803D',
  red500: '#EF4444',
  red700: '#B91C1C',
  amber500: '#F59E0B',
  amber700: '#B45309',
  text900: '#101828',
} as const;

export interface ColorScheme {
  brand: string;
  bgPrimary: string;
  bgSecondary: string;
  bgElevated: string;
  border: string;
  textPrimary: string;
  textSecondary: string;
  textOnAccent: string;
  accent: string;
  accentSecondary: string;
  success: string;
  error: string;
  warning: string;
  overlay: string;
}

export const colors: Record<'dark' | 'light', ColorScheme> = {
  dark: {
    brand: palette.violet500,
    bgPrimary: palette.ink900,
    bgSecondary: palette.ink800,
    bgElevated: palette.ink700,
    border: palette.ink600,
    textPrimary: palette.white,
    textSecondary: palette.ink300,
    textOnAccent: palette.white,
    accent: palette.violet550,
    accentSecondary: palette.violet300, // accent-coloured text on dark backgrounds
    success: palette.green500,
    error: palette.red500,
    warning: palette.amber500,
    overlay: 'rgba(11,13,18,0.72)',
  },
  light: {
    brand: palette.violet500,
    bgPrimary: palette.paper,
    bgSecondary: palette.white,
    bgElevated: palette.white,
    border: palette.slate200,
    textPrimary: palette.text900,
    textSecondary: palette.slate600,
    textOnAccent: palette.white,
    accent: palette.violet600,
    accentSecondary: palette.violet500,
    success: palette.green700,
    error: palette.red700,
    warning: palette.amber700,
    overlay: 'rgba(16,24,40,0.56)',
  },
};

/** 8-point grid; 4 is the documented exception for tight UI. */
export const spacing = { xxs: 4, xs: 8, sm: 12, md: 16, lg: 24, xl: 32, xxl: 40, xxxl: 48, huge: 64 } as const;

export const radii = { sm: 8, md: 12, lg: 20, full: 999 } as const;

export const typography = {
  display: { fontSize: 32, lineHeight: 40, fontWeight: '700' },
  title: { fontSize: 24, lineHeight: 32, fontWeight: '700' },
  headline: { fontSize: 20, lineHeight: 28, fontWeight: '600' },
  body: { fontSize: 16, lineHeight: 24, fontWeight: '400' },
  label: { fontSize: 14, lineHeight: 20, fontWeight: '600' },
  caption: { fontSize: 12, lineHeight: 16, fontWeight: '400' },
} as const;

/** Minimum touch target (iOS 44pt / Android 48dp — we use the larger). */
export const minTouchTarget = 48;

export const motion = { fast: 150, standard: 220, slow: 300 } as const;
