import { zodResolver } from '@hookform/resolvers/zod';
import { router, useLocalSearchParams } from 'expo-router';
import { Controller, useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';

import { AppText, Banner, Button, Screen, TextField } from '@/components';
import { useResetPasswordMutation } from '@/features/auth/authApi';
import { signOutLocally } from '@/features/auth/session';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import { useAppDispatch } from '@/store';
import { resetSchema, type ResetForm } from '@/validation/auth';

/** Deep link: posepilot://reset-password?token=… */
export default function ResetPasswordScreen() {
  const { t } = useTranslation();
  const dispatch = useAppDispatch();
  const errorMessage = useErrorMessage();
  const { token } = useLocalSearchParams<{ token?: string }>();
  const [reset, { isLoading, isSuccess, error }] = useResetPasswordMutation();
  const { control, handleSubmit, formState } = useForm<ResetForm>({
    resolver: zodResolver(resetSchema),
    defaultValues: { newPassword: '' },
  });

  const onSubmit = handleSubmit(async ({ newPassword }) => {
    if (!token) return;
    const ok = await reset({ token, new_password: newPassword })
      .unwrap()
      .then(() => true)
      .catch(() => false);
    // The server revokes every session on reset; drop the local one too.
    if (ok) await signOutLocally(dispatch);
  });

  if (!token) {
    return (
      <Screen>
        <Banner kind="error" message={t('auth.verifyFailed')} />
        <Button label={t('auth.login')} onPress={() => router.replace('/login')} />
      </Screen>
    );
  }

  return (
    <Screen>
      <AppText variant="title">{t('auth.resetTitle')}</AppText>
      {isSuccess ? <Banner kind="success" message={t('auth.resetDone')} /> : null}
      {error ? <Banner kind="error" message={errorMessage(error)} /> : null}
      {isSuccess ? (
        <Button label={t('auth.login')} onPress={() => router.replace('/login')} />
      ) : (
        <>
          <Controller
            control={control}
            name="newPassword"
            render={({ field }) => (
              <TextField
                label={t('auth.newPassword')}
                hint={t('auth.passwordHint')}
                value={field.value}
                onChangeText={field.onChange}
                onBlur={field.onBlur}
                secureTextEntry
                autoComplete="new-password"
                textContentType="newPassword"
                error={formState.errors.newPassword?.message && t(formState.errors.newPassword.message)}
              />
            )}
          />
          <Button label={t('common.continue')} loading={isLoading} onPress={() => void onSubmit()} />
        </>
      )}
    </Screen>
  );
}
