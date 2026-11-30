import { useTranslation } from 'react-i18next';

import { AppText, Banner, Button, Screen } from '@/components';
import { userUpdated } from '@/features/auth/authSlice';
import { signOutLocally } from '@/features/auth/session';
import { useAttestAgeMutation } from '@/features/privacy/privacyApi';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import { useAppDispatch } from '@/store';

/** Shown after social sign-in for new accounts that have not confirmed they are 18+. */
export default function AgeScreen() {
  const { t } = useTranslation();
  const dispatch = useAppDispatch();
  const errorMessage = useErrorMessage();
  const [attest, { isLoading, error }] = useAttestAgeMutation();

  const confirm = async () => {
    const user = await attest().unwrap().catch(() => null);
    if (user) dispatch(userUpdated(user));
  };

  return (
    <Screen
      footer={
        <>
          <Button testID="age-confirm" label={t('age.confirm')} loading={isLoading} onPress={confirm} />
          <Button variant="ghost" label={t('profile.logout')} onPress={() => signOutLocally(dispatch)} />
        </>
      }
    >
      <AppText variant="title">{t('age.title')}</AppText>
      <AppText tone="secondary">{t('age.body')}</AppText>
      {error ? <Banner kind="error" message={errorMessage(error)} /> : null}
    </Screen>
  );
}
