import { zodResolver } from '@hookform/resolvers/zod';
import { Controller, useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';

import { AppText, Banner, Button, Screen, TextField } from '@/components';
import { useForgotPasswordMutation } from '@/features/auth/authApi';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import { forgotSchema, type ForgotForm } from '@/validation/auth';

export default function ForgotPasswordScreen() {
  const { t } = useTranslation();
  const errorMessage = useErrorMessage();
  const [forgot, { isLoading, isSuccess, error }] = useForgotPasswordMutation();
  const { control, handleSubmit, formState } = useForm<ForgotForm>({
    resolver: zodResolver(forgotSchema),
    defaultValues: { email: '' },
  });

  const onSubmit = handleSubmit(async (values) => {
    await forgot(values).unwrap().catch(() => undefined);
  });

  return (
    <Screen>
      <AppText variant="title">{t('auth.forgotTitle')}</AppText>
      <AppText tone="secondary">{t('auth.forgotBody')}</AppText>
      {isSuccess ? <Banner kind="success" message={t('auth.forgotSent')} /> : null}
      {error ? <Banner kind="error" message={errorMessage(error)} /> : null}
      <Controller
        control={control}
        name="email"
        render={({ field }) => (
          <TextField
            label={t('auth.email')}
            value={field.value}
            onChangeText={field.onChange}
            onBlur={field.onBlur}
            autoCapitalize="none"
            keyboardType="email-address"
            autoComplete="email"
            error={formState.errors.email?.message && t(formState.errors.email.message)}
          />
        )}
      />
      <Button label={t('auth.sendLink')} loading={isLoading} onPress={() => void onSubmit()} />
    </Screen>
  );
}
