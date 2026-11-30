import '@/i18n';

import { DarkTheme, DefaultTheme, Stack, ThemeProvider } from 'expo-router';
import { useNetworkState } from 'expo-network';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';
import { GestureHandlerRootView } from 'react-native-gesture-handler';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import { Provider } from 'react-redux';

import { Banner } from '@/components';
import { bootstrapSession } from '@/features/auth/session';
import { useAppGate } from '@/features/auth/useAppGate';
import { store, useAppDispatch } from '@/store';
import { useTheme } from '@/theme';

void SplashScreen.preventAutoHideAsync();

function OfflineBanner() {
  const { t } = useTranslation();
  const network = useNetworkState();
  if (network.isConnected !== false) return null;
  return (
    <SafeAreaView edges={['top']} style={{ paddingHorizontal: 16 }}>
      <Banner kind="warning" message={t('offline.banner')} testID="offline-banner" />
    </SafeAreaView>
  );
}

function RootNavigator() {
  const dispatch = useAppDispatch();
  const gate = useAppGate();
  const theme = useTheme();

  useEffect(() => {
    void bootstrapSession(dispatch);
  }, [dispatch]);

  useEffect(() => {
    if (gate.ready) void SplashScreen.hideAsync();
  }, [gate.ready]);

  if (!gate.ready) return null; // splash stays visible

  const navTheme = theme.scheme === 'dark' ? DarkTheme : DefaultTheme;
  return (
    <ThemeProvider
      value={{
        ...navTheme,
        colors: {
          ...navTheme.colors,
          background: theme.colors.bgPrimary,
          card: theme.colors.bgSecondary,
          text: theme.colors.textPrimary,
          border: theme.colors.border,
          primary: theme.colors.accentSecondary,
        },
      }}
    >
      <StatusBar style={theme.scheme === 'dark' ? 'light' : 'dark'} />
      <View style={{ flex: 1, backgroundColor: theme.colors.bgPrimary }}>
        <OfflineBanner />
        <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: theme.colors.bgPrimary } }}>
          <Stack.Protected guard={gate.signedOut}>
            <Stack.Screen name="welcome" />
            <Stack.Screen name="onboarding" />
            <Stack.Screen name="login" />
            <Stack.Screen name="register" />
            <Stack.Screen name="forgot-password" />
          </Stack.Protected>

          <Stack.Protected guard={gate.needsAge}>
            <Stack.Screen name="age" />
          </Stack.Protected>

          <Stack.Protected guard={gate.needsConsent}>
            <Stack.Screen name="consent" />
          </Stack.Protected>

          <Stack.Protected guard={gate.member}>
            <Stack.Screen name="(tabs)" />
            <Stack.Screen name="settings/sessions" options={{ headerShown: true, title: '' }} />
            <Stack.Screen name="settings/privacy" options={{ headerShown: true, title: '' }} />
            <Stack.Screen name="settings/delete-account" options={{ headerShown: true, title: '' }} />
            <Stack.Screen name="studio/new" options={{ headerShown: true, title: '' }} />
            <Stack.Screen name="references/index" options={{ headerShown: true, title: '' }} />
            <Stack.Screen name="references/[id]" options={{ headerShown: true, title: '' }} />
            <Stack.Screen name="destinations/[id]" options={{ headerShown: true, title: '' }} />
            <Stack.Screen name="jobs/[id]" options={{ headerShown: true, title: '', gestureEnabled: true }} />
            <Stack.Screen name="poses/[id]" options={{ headerShown: true, title: '' }} />
            <Stack.Screen name="templates/[id]" options={{ headerShown: true, title: '' }} />
            <Stack.Screen name="guided/[slug]" options={{ headerShown: false }} />
            <Stack.Screen name="captures/[id]" options={{ headerShown: true, title: '' }} />
          </Stack.Protected>

          {/* Deep-link targets reachable in any auth state. */}
          <Stack.Screen name="reset-password" />
          <Stack.Screen name="verify-email" />
        </Stack>
      </View>
    </ThemeProvider>
  );
}

export default function RootLayout() {
  return (
    <GestureHandlerRootView style={{ flex: 1 }}>
      <SafeAreaProvider>
        <Provider store={store}>
          <RootNavigator />
        </Provider>
      </SafeAreaProvider>
    </GestureHandlerRootView>
  );
}
