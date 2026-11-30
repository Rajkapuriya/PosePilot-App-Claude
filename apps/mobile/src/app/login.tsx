import { zodResolver } from '@hookform/resolvers/zod';
import { router } from 'expo-router';
import { Controller, useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';

import { AppText, Banner, Button, Screen, TextField } from '@/components';
import { useLoginMutation } from '@/features/auth/authApi';
import { completeSignIn } from '@/features/auth/session';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import { useAppDispatch } from '@/store';
import { loginSchema, type LoginForm } from '@/validation/auth';

export default function LoginScreen() {
  const { t } = useTranslation();
  const dispatch = useAppDispatch();
  const errorMessage = useErrorMessage();
  const [login, { isLoading, error }] = useLoginMutation();
  const { control, handleSubmit, formState } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '' },
  });

  const onSubmit = handleSubmit(async (values) => {
    const tokens = await login(values).unwrap().catch(() => null);
    if (tokens) await completeSignIn(dispatch, tokens);
  });

  return (
    <Screen>
      <AppText variant="title">{t('auth.loginTitle')}</AppText>
      {error ? <Banner kind="error" message={errorMessage(error)} testID="login-error" /> : null}
      <Controller
        control={control}
        name="email"
        render={({ field }) => (
          <TextField
            testID="login-email"
            label={t('auth.email')}
            value={field.value}
            onChangeText={field.onChange}
            onBlur={field.onBlur}
            autoCapitalize="none"
            autoComplete="email"
            keyboardType="email-address"
            textContentType="username"
            error={formState.errors.email?.message && t(formState.errors.email.message)}
          />
        )}
      />
      <Controller
        control={control}
        name="password"
        render={({ field }) => (
          <TextField
            testID="login-password"
            label={t('auth.password')}
            value={field.value}
            onChangeText={field.onChange}
            onBlur={field.onBlur}
            secureTextEntry
            autoComplete="current-password"
            textContentType="password"
            onSubmitEditing={() => void onSubmit()}
            error={formState.errors.password?.message && t(formState.errors.password.message)}
          />
        )}
      />
      <Button testID="login-submit" label={t('auth.login')} loading={isLoading} onPress={() => void onSubmit()} />
      <Button variant="ghost" label={t('auth.forgot')} onPress={() => router.push('/forgot-password')} />
      <Button variant="ghost" label={t('auth.noAccount')} onPress={() => router.replace('/register')} />
    </Screen>
  );
}
