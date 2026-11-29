/** Reference profiles: list + create (with the authorisation attestation). */
import { router } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import {
  AppText,
  Banner,
  Button,
  Card,
  Checkbox,
  EmptyState,
  ErrorState,
  LoadingState,
  Screen,
  TextField,
} from '@/components';
import { useCreateReferenceProfileMutation, useReferenceProfilesQuery } from '@/features/studio/studioApi';
import { useErrorMessage } from '@/hooks/useErrorMessage';

export default function ReferenceProfilesScreen() {
  const { t } = useTranslation();
  const errorMessage = useErrorMessage();
  const profiles = useReferenceProfilesQuery();
  const [create, createState] = useCreateReferenceProfileMutation();
  const [label, setLabel] = useState('');
  const [attested, setAttested] = useState(false);

  const onCreate = async () => {
    try {
      const profile = await create({ label: label.trim(), relationship: 'self', confirm_authorized: attested }).unwrap();
      setLabel('');
      setAttested(false);
      router.push({ pathname: '/references/[id]', params: { id: profile.id } });
    } catch {
      // Rendered from mutation state.
    }
  };

  return (
    <Screen>
      <AppText variant="title">{t('references.title')}</AppText>
      <AppText tone="secondary">{t('references.body')}</AppText>
      {profiles.isLoading ? <LoadingState /> : null}
      {profiles.error ? <ErrorState error={profiles.error} onRetry={profiles.refetch} /> : null}
      {profiles.data?.length === 0 ? (
        <EmptyState title={t('references.emptyTitle')} body={t('references.emptyBody')} />
      ) : null}
      {(profiles.data ?? []).map((p) => (
        <Card
          key={p.id}
          accessibilityLabel={p.label}
          onPress={() => router.push({ pathname: '/references/[id]', params: { id: p.id } })}
        >
          <AppText variant="headline">{p.label}</AppText>
          <AppText tone="secondary">
            {t('references.photoCount', { count: p.ready_image_count, max: p.max_images })}
          </AppText>
        </Card>
      ))}

      <Card>
        <AppText variant="headline">{t('references.newTitle')}</AppText>
        <TextField label={t('references.label')} value={label} onChangeText={setLabel} maxLength={60} />
        <Checkbox label={t('references.attest')} checked={attested} onChange={setAttested} />
        {createState.error ? <Banner kind="error" message={errorMessage(createState.error)} /> : null}
        <Button
          label={t('references.create')}
          disabled={!label.trim() || !attested}
          loading={createState.isLoading}
          onPress={() => void onCreate()}
        />
      </Card>
    </Screen>
  );
}
