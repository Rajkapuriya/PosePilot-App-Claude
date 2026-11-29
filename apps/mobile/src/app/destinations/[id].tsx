/** Scene analysis result: lighting, subject zones, hazards — plus "start a photoshoot here". */
import { router, useLocalSearchParams } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';

import { AppText, Banner, Button, Card, ErrorState, LoadingState, RemoteImage, Screen } from '@/components';
import { useDeleteDestinationMutation, useDestinationQuery } from '@/features/studio/studioApi';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import { useTheme } from '@/theme';

export default function DestinationScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useTranslation();
  const { colors } = useTheme();
  const errorMessage = useErrorMessage();
  const destination = useDestinationQuery(id);
  const [remove, removeState] = useDeleteDestinationMutation();

  if (destination.isLoading) return <Screen><LoadingState /></Screen>;
  if (!destination.data) return <Screen><ErrorState error={destination.error} onRetry={destination.refetch} /></Screen>;
  const d = destination.data;
  const a = d.analysis;

  return (
    <Screen>
      <RemoteImage image={d.image} label={d.name ?? t('studio.destinationUnnamed')} aspectRatio={4 / 3}>
        {(a?.subject_zones ?? []).map((zone, i) => (
          <View
            key={i}
            accessible={false}
            style={{
              position: 'absolute',
              left: `${zone.bbox[0] * 100}%`,
              top: `${zone.bbox[1] * 100}%`,
              width: `${zone.bbox[2] * 100}%`,
              height: `${zone.bbox[3] * 100}%`,
              borderWidth: 2,
              borderStyle: 'dashed',
              borderColor: zone.suitability === 'good' ? colors.success : colors.warning,
            }}
          />
        ))}
      </RemoteImage>
      {d.analysis_provider === 'mock' ? <Banner kind="warning" message={t('destination.mockAnalysis')} /> : null}
      {a ? (
        <>
          <AppText>{a.summary}</AppText>
          <Card>
            <AppText variant="label">{t('destination.lighting')}</AppText>
            <AppText tone="secondary">
              {[
                t(`destination.quality.${a.lighting.quality}`),
                t(`destination.time.${a.lighting.time_of_day}`),
                t(`destination.direction.${a.lighting.direction}`),
              ].join(' · ')}
            </AppText>
            <AppText variant="label">{t('destination.zones')}</AppText>
            {a.subject_zones.map((z, i) => (
              <AppText key={i} tone="secondary">{`${z.suitability === 'good' ? '✓' : '○'} ${z.label}`}</AppText>
            ))}
          </Card>
          {a.hazards.map((h) => (
            <Banner key={h} kind="warning" message={t(`destination.hazards.${h}`)} />
          ))}
        </>
      ) : (
        <AppText tone="secondary">{t(`destination.status.${d.analysis_status}`)}</AppText>
      )}
      <Button label={t('destination.startHere')} onPress={() => router.push('/studio/new')} />
      <Button
        variant="destructive"
        label={t('destination.delete')}
        loading={removeState.isLoading}
        onPress={() =>
          void remove(d.id)
            .unwrap()
            .then(() => router.back())
            .catch(() => undefined)
        }
      />
      {removeState.error ? <Banner kind="error" message={errorMessage(removeState.error)} /> : null}
    </Screen>
  );
}
