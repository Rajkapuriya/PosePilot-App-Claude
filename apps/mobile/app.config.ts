import type { ConfigContext, ExpoConfig } from 'expo/config';

/**
 * Brand, identifiers and environment are configurable (APP_VARIANT = development | staging | production).
 * Bundle identifiers are placeholders until the company/trademark is finalised.
 */
const VARIANT = (process.env.APP_VARIANT ?? 'development') as 'development' | 'staging' | 'production';
const BRAND = process.env.APP_BRAND_NAME ?? 'PosePilot AI';
const BASE_ID = process.env.APP_BUNDLE_ID ?? 'com.example.posepilot';
const SUFFIX = { development: '.dev', staging: '.staging', production: '' }[VARIANT];
const NAME_SUFFIX = { development: ' (Dev)', staging: ' (Staging)', production: '' }[VARIANT];

export default ({ config }: ConfigContext): ExpoConfig => ({
  ...config,
  name: `${BRAND}${NAME_SUFFIX}`,
  slug: 'posepilot-ai',
  version: '0.1.0',
  orientation: 'portrait',
  icon: './assets/images/icon.png',
  scheme: process.env.APP_SCHEME ?? 'posepilot',
  userInterfaceStyle: 'automatic',
  ios: {
    bundleIdentifier: `${BASE_ID}${SUFFIX}`,
    icon: './assets/expo.icon',
    supportsTablet: false,
    // No cross-app tracking SDKs, so no App Tracking Transparency prompt is needed.
    config: { usesNonExemptEncryption: false },
  },
  android: {
    package: `${BASE_ID}${SUFFIX}`,
    adaptiveIcon: {
      backgroundColor: '#0B0D12',
      foregroundImage: './assets/images/android-icon-foreground.png',
      backgroundImage: './assets/images/android-icon-background.png',
      monochromeImage: './assets/images/android-icon-monochrome.png',
    },
    predictiveBackGestureEnabled: false,
    // Photos must not end up in cloud backups unencrypted.
    allowBackup: false,
    blockedPermissions: ['android.permission.RECORD_AUDIO', 'android.permission.ACCESS_FINE_LOCATION'],
  },
  web: { output: 'static', favicon: './assets/images/favicon.png' },
  plugins: [
    'expo-router',
    ['expo-splash-screen', { backgroundColor: '#0B0D12', image: './assets/images/splash-icon.png', imageWidth: 76 }],
    'expo-secure-store',
    'expo-localization',
    [
      'expo-image-picker',
      {
        photosPermission:
          'Allow access to the photos you choose so we can suggest poses for you and your destination.',
        cameraPermission: 'Allow camera access so you can take reference and destination photos.',
        microphonePermission: false,
      },
    ],
  ],
  experiments: { typedRoutes: true, reactCompiler: true },
  extra: { variant: VARIANT },
});
