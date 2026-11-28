import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { AppText, Banner, Button, Screen, TextField } from '@/components';
import { signOutLocally } from '@/features/auth/session';
import { useDeleteAccountMutation } from '@/features/privacy/privacyApi';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import { preferences } from '@/services/storage/preferences';
import { useAppDispatch, useAppSelector } from '@/store';

/** In-app account deletion (Apple 5.1.1(v) / Google Play requirement). */
export default function DeleteAccountScreen() {
  const { t } = useTranslation();
  const dispatch = useAppDispatch();
  const errorMessage = useErrorMessage();
  const user = useAppSelector((s) => s.auth.user);
  const [confirmText, setConfirmText] = useState('');
  const [password, setPassword] = useState('');
  const [remove, { isLoading, error }] = useDeleteAccountMutation();
  // Guest and social-only accounts have no password; the server only checks when one is set.
  const needsPassword = !!user?.email && !user.is_guest;

  const onDelete = async () => {
    const ok = await remove({ password: needsPassword ? password : undefined })
      .unwrap()
      .then(() => true)
      .catch(() => false);
    if (ok) {
      preferences.clearAll();
      await signOutLocally(dispatch);
    }
  };

  return (
    <Screen>
      <AppText variant="title">{t('deleteAccount.title')}</AppText>
      <AppText>{t('deleteAccount.body')}</AppText>
      <Banner kind="warning" message={t('deleteAccount.subscriptionWarning')} />
      {error ? <Banner kind="error" message={errorMessage(error)} /> : null}
      {needsPassword ? (
        <TextField
          label={t('auth.password')}
          value={password}
          onChangeText={setPassword}
          secureTextEntry
          autoComplete="current-password"
        />
      ) : null}
      <TextField
        testID="delete-confirm-text"
        label={t('deleteAccount.typeToConfirm')}
        value={confirmText}
        onChangeText={setConfirmText}
        autoCapitalize="characters"
        autoCorrect={false}
      />
      <Button
        testID="delete-confirm"
        variant="destructive"
        label={t('deleteAccount.confirm')}
        disabled={confirmText.trim() !== 'DELETE'}
        loading={isLoading}
        onPress={onDelete}
      />
    </Screen>
  );
}
