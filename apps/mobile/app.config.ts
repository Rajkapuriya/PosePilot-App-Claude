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
    permissions: ['android.permission.CAMERA'],
    // Added by libraries but never used here; keep the install-time permission list honest.
    blockedPermissions: [
      'android.permission.RECORD_AUDIO',
      'android.permission.ACCESS_FINE_LOCATION',
      'android.permission.ACTIVITY_RECOGNITION',
      'android.permission.READ_MEDIA_VISUAL_USER_SELECTED',
      // React Native's dev overlay needs it; release builds must not be able to draw over apps.
      ...(VARIANT === 'development' ? [] : ['android.permission.SYSTEM_ALERT_WINDOW']),
    ],
  },
  web: { output: 'static', favicon: './assets/images/favicon.png' },
  plugins: [
    'expo-router',
    ['expo-splash-screen', { backgroundColor: '#0B0D12', image: './assets/images/splash-icon.png', imageWidth: 76 }],
    ['expo-secure-store', { faceIDPermission: false }], // no biometrics in this app (ADR-008)
    ['expo-sensors', { motionPermission: false }], // only the accelerometer, which needs none
    'expo-localization',
    [
      'expo-image-picker',
      {
        photosPermission:
          'Allow access to the photos you choose so we can suggest poses for you and your destination.',
        cameraPermission:
          'Allow camera access to guide your pose live on this device and to take photos. Live video is never recorded or uploaded.',
        microphonePermission: false,
      },
    ],
    [
      'expo-media-library',
      {
        photosPermission: false,
        savePhotosPermission: 'Allow saving the photos you take to your photo library.',
        granularPermissions: [], // write-only: the app never browses your gallery
      },
    ],
    // On-device pose estimation (TFLite, GPU resizer) needs Android 8.0 (API 26) or newer.
    ['expo-build-properties', { android: { minSdkVersion: 26 } }],
  ],
  experiments: { typedRoutes: true, reactCompiler: true },
  extra: { variant: VARIANT },
});
