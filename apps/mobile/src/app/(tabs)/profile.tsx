import { router } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';

import { AppText, Banner, Button, Screen } from '@/components';
import { useLogoutAllMutation, useLogoutMutation } from '@/features/auth/authApi';
import { userUpdated } from '@/features/auth/authSlice';
import { signOutLocally } from '@/features/auth/session';
import { useUpdateMeMutation } from '@/features/privacy/privacyApi';
import { changeLocale, SUPPORTED_LOCALES, type AppLocale } from '@/i18n';
import { useAppDispatch, useAppSelector } from '@/store';
import { useTheme } from '@/theme';

const LOCALE_NAMES: Record<AppLocale, string> = { en: 'English', hi: 'हिन्दी', gu: 'ગુજરાતી' };

export default function ProfileScreen() {
  const { t, i18n } = useTranslation();
  const { spacing } = useTheme();
  const dispatch = useAppDispatch();
  const user = useAppSelector((s) => s.auth.user);
  const [logout, logoutState] = useLogoutMutation();
  const [logoutAll, logoutAllState] = useLogoutAllMutation();
  const [updateMe] = useUpdateMeMutation();

  const setLanguage = async (locale: AppLocale) => {
    await changeLocale(locale);
    const updated = await updateMe({ locale }).unwrap().catch(() => null);
    if (updated) dispatch(userUpdated(updated));
  };

  const signOut = async () => {
    // Revoke server-side when reachable; always clear locally.
    await logout().unwrap().catch(() => undefined);
    await signOutLocally(dispatch);
  };

  const signOutEverywhere = async () => {
    const ok = await logoutAll()
      .unwrap()
      .then(() => true)
      .catch(() => false);
    if (ok) await signOutLocally(dispatch);
  };

  return (
    <Screen>
      <AppText variant="title">{t('profile.title')}</AppText>
      <AppText tone="secondary">{user?.is_guest ? t('profile.guest') : user?.email}</AppText>

      <AppText variant="headline">{t('profile.language')}</AppText>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs }}>
        {SUPPORTED_LOCALES.map((locale) => (
          <Button
            key={locale}
            variant={i18n.language === locale ? 'primary' : 'secondary'}
            label={LOCALE_NAMES[locale]}
            accessibilityState={{ selected: i18n.language === locale }}
            onPress={() => setLanguage(locale)}
          />
        ))}
      </View>

      <Button variant="secondary" label={t('profile.privacy')} onPress={() => router.push('/settings/privacy')} />
      <Button variant="secondary" label={t('profile.sessions')} onPress={() => router.push('/settings/sessions')} />
      {logoutAllState.error ? <Banner kind="error" message={t('errors.generic')} /> : null}
      <Button variant="secondary" label={t('profile.logout')} loading={logoutState.isLoading} onPress={signOut} />
      <Button
        variant="secondary"
        label={t('profile.logoutAll')}
        loading={logoutAllState.isLoading}
        onPress={signOutEverywhere}
      />
      <Button
        variant="destructive"
        label={t('profile.deleteAccount')}
        onPress={() => router.push('/settings/delete-account')}
      />
    </Screen>
  );
}
