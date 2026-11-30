/** Pose library: search + accessible filters (seated, wheelchair-friendly, couples, easy, saved). */
import { router } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { FlatList, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { AppText, Card, Chip, EmptyState, ErrorState, LoadingState, PoseFigure, TextField } from '@/components';
import { FILTERS, toQuery, type FilterKey } from '@/features/studio/libraryFilters';
import { useTemplatesQuery } from '@/features/studio/studioApi';
import { useTheme } from '@/theme';

export default function ExploreScreen() {
  const { t } = useTranslation();
  const { colors, spacing } = useTheme();
  const [active, setActive] = useState<Set<FilterKey>>(new Set());
  const [q, setQ] = useState('');
  const templates = useTemplatesQuery(toQuery(active, q));

  const toggle = (key: FilterKey) =>
    setActive((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: colors.bgPrimary }} edges={['top', 'left', 'right']}>
      <FlatList
        data={templates.data ?? []}
        keyExtractor={(item) => item.id}
        contentContainerStyle={{ gap: spacing.sm, padding: spacing.lg }}
        keyboardShouldPersistTaps="handled"
        ListHeaderComponent={
          <View style={{ gap: spacing.md, marginBottom: spacing.sm }}>
            <AppText variant="title">{t('library.title')}</AppText>
            <TextField label={t('library.search')} value={q} onChangeText={setQ} returnKeyType="search" />
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs }}>
              {FILTERS.map((key) => (
                <Chip key={key} label={t(`library.filters.${key}`)} selected={active.has(key)} onPress={() => toggle(key)} />
              ))}
            </View>
            {templates.isFetching && !templates.data ? <LoadingState /> : null}
            {templates.error ? <ErrorState error={templates.error} onRetry={templates.refetch} /> : null}
          </View>
        }
        ListEmptyComponent={
          templates.data ? <EmptyState title={t('library.emptyTitle')} body={t('library.emptyBody')} /> : undefined
        }
        renderItem={({ item }) => (
          <Card
            accessibilityLabel={`${item.title}. ${item.description}`}
            onPress={() => router.push({ pathname: '/templates/[id]', params: { id: item.id } })}
          >
            <View style={{ flexDirection: 'row', gap: spacing.md }}>
              <PoseFigure
                keypoints={item.target_keypoints}
                width={72}
                height={item.orientation === 'landscape' ? 54 : 96}
              />
              <View style={{ flex: 1, gap: spacing.xxs }}>
                <AppText variant="label">{item.is_favorite ? `★ ${item.title}` : item.title}</AppText>
                <AppText variant="caption" tone="secondary" numberOfLines={2}>
                  {item.description}
                </AppText>
                <AppText variant="caption" tone="secondary">
                  {[t(`studio.difficulties.${item.difficulty}`), t(`library.postures.${item.posture}`)].join(' · ')}
                </AppText>
              </View>
            </View>
          </Card>
        )}
      />
    </SafeAreaView>
  );
}
