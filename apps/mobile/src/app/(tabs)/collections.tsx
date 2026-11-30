/** Collections: saved poses, all AI previews, your real photos, and your places. */
import { router } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, View } from 'react-native';

import { AIBadge, AppText, Chip, EmptyState, ErrorState, LoadingState, RemoteImage, Screen } from '@/components';
import {
  useCapturesQuery,
  useDestinationsQuery,
  useGalleryQuery,
  useTemplatesQuery,
} from '@/features/studio/studioApi';
import type { GeneratedPose, SignedImage } from '@/services/api/types';
import { useTheme } from '@/theme';

type Tab = 'saved' | 'previews' | 'photos' | 'places';
const TABS: Tab[] = ['saved', 'previews', 'photos', 'places'];

interface Tile {
  id: string;
  label: string;
  image: SignedImage | null | undefined;
  ai?: { mock: boolean };
  onPress(): void;
}

function Grid({ tiles }: { tiles: Tile[] }) {
  const { spacing } = useTheme();
  return (
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm }}>
      {tiles.map((tile) => (
        <Pressable
          key={tile.id}
          accessibilityRole="button"
          accessibilityLabel={tile.label}
          onPress={tile.onPress}
          style={{ width: '48%', gap: spacing.xxs }}
        >
          <RemoteImage image={tile.image} label={tile.label}>
            {tile.ai ? <AIBadge mock={tile.ai.mock} /> : null}
          </RemoteImage>
          <AppText variant="caption" numberOfLines={1}>{tile.label}</AppText>
        </Pressable>
      ))}
    </View>
  );
}

export default function CollectionsScreen() {
  const { t } = useTranslation();
  const { spacing } = useTheme();
  const [tab, setTab] = useState<Tab>('saved');
  const savedPoses = useGalleryQuery({ favorites: true }, { skip: tab !== 'saved' });
  const savedTemplates = useTemplatesQuery({ favorites: true }, { skip: tab !== 'saved' });
  const previews = useGalleryQuery({}, { skip: tab !== 'previews' });
  const captures = useCapturesQuery(undefined, { skip: tab !== 'photos' });
  const places = useDestinationsQuery(undefined, { skip: tab !== 'places' });

  const active = { saved: savedPoses, previews, photos: captures, places }[tab];
  const poseTile = (p: GeneratedPose): Tile => ({
    id: p.id,
    label: p.title ?? t('pose.untitled'),
    image: p.preview,
    ai: { mock: p.is_mock },
    onPress: () => router.push({ pathname: '/poses/[id]', params: { id: p.id } }),
  });

  let tiles: Tile[] = [];
  if (tab === 'saved') tiles = (savedPoses.data?.items ?? []).map(poseTile);
  if (tab === 'previews') tiles = (previews.data?.items ?? []).map(poseTile);
  if (tab === 'photos')
    tiles = (captures.data?.items ?? []).map((c) => ({
      id: c.id,
      label: c.compare_title ?? t('capture.title'),
      image: c.photo,
      onPress: () => router.push({ pathname: '/captures/[id]', params: { id: c.id } }),
    }));
  if (tab === 'places')
    tiles = (places.data?.items ?? []).map((d) => ({
      id: d.id,
      label: d.name ?? t('studio.destinationUnnamed'),
      image: d.image,
      onPress: () => router.push({ pathname: '/destinations/[id]', params: { id: d.id } }),
    }));
  const templates = tab === 'saved' ? (savedTemplates.data ?? []) : [];
  const empty = !active.isLoading && !active.error && tiles.length === 0 && templates.length === 0;

  return (
    <Screen>
      <AppText variant="title">{t('collections.title')}</AppText>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs }} accessibilityRole="tablist">
        {TABS.map((key) => (
          <Chip key={key} label={t(`collections.tabs.${key}`)} selected={tab === key} onPress={() => setTab(key)} />
        ))}
      </View>
      {active.isLoading ? <LoadingState /> : null}
      {active.error ? <ErrorState error={active.error} onRetry={active.refetch} /> : null}
      {empty ? <EmptyState title={t(`collections.empty.${tab}Title`)} body={t(`collections.empty.${tab}Body`)} /> : null}
      <Grid tiles={tiles} />
      {templates.map((tpl) => (
        <Pressable
          key={tpl.id}
          accessibilityRole="button"
          accessibilityLabel={tpl.title}
          onPress={() => router.push({ pathname: '/templates/[id]', params: { id: tpl.id } })}
          style={{ minHeight: 48, justifyContent: 'center' }}
        >
          <AppText>{`★ ${tpl.title}`}</AppText>
        </Pressable>
      ))}
    </Screen>
  );
}
