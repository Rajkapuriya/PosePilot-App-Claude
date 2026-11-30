import { zodResolver } from '@hookform/resolvers/zod';
import { router } from 'expo-router';
import { useState } from 'react';
import { Controller, useForm, useWatch } from 'react-hook-form';
import { useTranslation } from 'react-i18next';

import { AppText, Banner, Button, Checkbox, Screen, TextField } from '@/components';
import { useGuestMutation, useRegisterMutation } from '@/features/auth/authApi';
import { completeSignIn } from '@/features/auth/session';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import { useAppDispatch } from '@/store';
import { registerSchema, type RegisterForm } from '@/validation/auth';

export default function RegisterScreen() {
  const { t, i18n } = useTranslation();
  const dispatch = useAppDispatch();
  const errorMessage = useErrorMessage();
  const [register, registerState] = useRegisterMutation();
  const [guest, guestState] = useGuestMutation();
  const [guestAgeError, setGuestAgeError] = useState(false);
  const { control, handleSubmit, formState } = useForm<RegisterForm>({
    resolver: zodResolver(registerSchema),
    defaultValues: { email: '', password: '', confirmOver18: false },
  });
  const over18 = useWatch({ control, name: 'confirmOver18' });
  const apiError = registerState.error ?? guestState.error;

  const onSubmit = handleSubmit(async ({ email, password }) => {
    const tokens = await register({ email, password, locale: i18n.language }).unwrap().catch(() => null);
    if (tokens) await completeSignIn(dispatch, tokens);
  });

  const onGuest = async () => {
    if (!over18) {
      setGuestAgeError(true);
      return;
    }
    const tokens = await guest({ locale: i18n.language }).unwrap().catch(() => null);
    if (tokens) await completeSignIn(dispatch, tokens);
  };

  const fieldError = (key?: string) => (key ? t(key) : undefined);

  return (
    <Screen>
      <AppText variant="title">{t('auth.registerTitle')}</AppText>
      {apiError ? <Banner kind="error" message={errorMessage(apiError)} testID="register-error" /> : null}
      <Controller
        control={control}
        name="email"
        render={({ field }) => (
          <TextField
            testID="register-email"
            label={t('auth.email')}
            value={field.value}
            onChangeText={field.onChange}
            onBlur={field.onBlur}
            autoCapitalize="none"
            autoComplete="email"
            keyboardType="email-address"
            textContentType="username"
            error={fieldError(formState.errors.email?.message)}
          />
        )}
      />
      <Controller
        control={control}
        name="password"
        render={({ field }) => (
          <TextField
            testID="register-password"
            label={t('auth.password')}
            hint={t('auth.passwordHint')}
            value={field.value}
            onChangeText={field.onChange}
            onBlur={field.onBlur}
            secureTextEntry
            autoComplete="new-password"
            textContentType="newPassword"
            error={fieldError(formState.errors.password?.message)}
          />
        )}
      />
      <Controller
        control={control}
        name="confirmOver18"
        render={({ field }) => (
          <Checkbox
            testID="register-over18"
            label={t('auth.over18')}
            checked={field.value}
            onChange={(next) => {
              setGuestAgeError(false);
              field.onChange(next);
            }}
            error={
              fieldError(formState.errors.confirmOver18?.message) ??
              (guestAgeError ? t('validation.over18Required') : undefined)
            }
          />
        )}
      />
      <Button testID="register-submit" label={t('auth.register')} loading={registerState.isLoading} onPress={() => void onSubmit()} />
      <AppText tone="secondary" style={{ textAlign: 'center' }}>
        {t('common.or')}
      </AppText>
      <Button variant="secondary" label={t('auth.continueAsGuest')} loading={guestState.isLoading} onPress={onGuest} />
      <Button variant="ghost" label={t('welcome.haveAccount')} onPress={() => router.replace('/login')} />
    </Screen>
  );
}
