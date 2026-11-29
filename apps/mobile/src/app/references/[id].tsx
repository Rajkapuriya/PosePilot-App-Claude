/** One reference profile: add photos (with quality hints), remove photos, delete profile. */
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, View } from 'react-native';

import { AppText, Banner, Button, Chip, ErrorState, LoadingState, RemoteImage, Screen } from '@/components';
import {
  useAddReferenceImageMutation,
  useDeleteReferenceProfileMutation,
  useReferenceProfilesQuery,
  useRemoveReferenceImageMutation,
} from '@/features/studio/studioApi';
import { UploadControls } from '@/features/studio/UploadControls';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import { useTheme } from '@/theme';

type Role = 'selfie' | 'full_body';

export default function ReferenceProfileScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useTranslation();
  const { spacing } = useTheme();
  const errorMessage = useErrorMessage();
  const profiles = useReferenceProfilesQuery();
  const [addImage, addState] = useAddReferenceImageMutation();
  const [removeImage, removeState] = useRemoveReferenceImageMutation();
  const [deleteProfile, deleteState] = useDeleteReferenceProfileMutation();
  const [role, setRole] = useState<Role>('selfie');

  if (profiles.isLoading) return <Screen><LoadingState /></Screen>;
  const profile = profiles.data?.find((p) => p.id === id);
  if (!profile) return <Screen><ErrorState error={profiles.error ?? { status: 404 }} onRetry={profiles.refetch} /></Screen>;
  const full = profile.images.length >= profile.max_images;

  return (
    <Screen>
      <AppText variant="title">{profile.label}</AppText>
      <AppText tone="secondary">{t('references.tips')}</AppText>
      <Banner kind="info" message={t('references.privacy')} />

      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm }}>
        {profile.images.map((img) => (
          <View key={img.id} style={{ width: '31%', gap: spacing.xxs }}>
            <RemoteImage image={img.image} label={t(`references.roles.${img.role}`)} />
            {(img.image.quality_hints ?? []).map((hint) => (
              <AppText key={hint} variant="caption" tone="secondary">
                {`! ${t(`hints.${hint}`, { defaultValue: t('hints.generic') })}`}
              </AppText>
            ))}
            {img.image.status === 'processing' ? (
              <AppText variant="caption" tone="secondary">{t('references.checking')}</AppText>
            ) : null}
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={t('references.removePhoto')}
              onPress={() => void removeImage({ profileId: profile.id, imageId: img.id })}
              style={{ minHeight: 44, justifyContent: 'center' }}
            >
              <AppText variant="caption" tone="error">{t('references.remove')}</AppText>
            </Pressable>
          </View>
        ))}
      </View>
      {removeState.error ? <Banner kind="error" message={errorMessage(removeState.error)} /> : null}

      {full ? (
        <Banner kind="info" message={t('references.full', { max: profile.max_images })} />
      ) : (
        <>
          <AppText variant="label">{t('references.photoType')}</AppText>
          <View style={{ flexDirection: 'row', gap: spacing.xs }}>
            {(['selfie', 'full_body'] as const).map((r) => (
              <Chip key={r} label={t(`references.roles.${r}`)} selected={role === r} onPress={() => setRole(r)} />
            ))}
          </View>
          <UploadControls
            kind="reference"
            disabled={addState.isLoading}
            onUploaded={async (media) => {
              await addImage({ profileId: profile.id, mediaId: media.id, role }).unwrap().catch(() => undefined);
            }}
          />
          {addState.error ? <Banner kind="error" message={errorMessage(addState.error)} /> : null}
        </>
      )}

      <Button
        variant="destructive"
        label={t('references.deleteProfile')}
        loading={deleteState.isLoading}
        onPress={() =>
          void deleteProfile(profile.id)
            .unwrap()
            .then(() => router.back())
            .catch(() => undefined)
        }
      />
      {deleteState.error ? <Banner kind="error" message={errorMessage(deleteState.error)} /> : null}
    </Screen>
  );
}
