/** Choose a pose for guided capture. Uses the bundled pack, so it works offline and costs nothing. */
import { router } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { FlatList, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { AppText, Card, Chip, PoseFigure } from '@/components';
import { OFFLINE_POSES } from '@/features/camera/offlinePoses';
import { useTheme } from '@/theme';

export default function CameraScreen() {
  const { t } = useTranslation();
  const { colors, spacing } = useTheme();
  const [seated, setSeated] = useState(false);
  const [wheelchair, setWheelchair] = useState(false);
  const poses = OFFLINE_POSES.filter(
    (p) =>
      (!seated || p.posture === 'seated') &&
      (!wheelchair || p.accessibility_tags.includes('wheelchair_friendly')),
  );

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: colors.bgPrimary }} edges={['top', 'left', 'right']}>
      <FlatList
        data={poses}
        keyExtractor={(p) => p.slug}
        contentContainerStyle={{ gap: spacing.sm, padding: spacing.lg }}
        ListHeaderComponent={
          <View style={{ gap: spacing.sm, marginBottom: spacing.sm }}>
            <AppText variant="title">{t('camera.chooseTitle')}</AppText>
            <AppText tone="secondary">{t('camera.chooseBody')}</AppText>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs }}>
              <Chip label={t('library.filters.seated')} selected={seated} onPress={() => setSeated(!seated)} />
              <Chip
                label={t('library.filters.wheelchair')}
                selected={wheelchair}
                onPress={() => setWheelchair(!wheelchair)}
              />
            </View>
          </View>
        }
        renderItem={({ item }) => (
          <Card
            accessibilityLabel={`${item.title}. ${item.description}`}
            onPress={() => router.push({ pathname: '/guided/[slug]', params: { slug: item.slug } })}
          >
            <View style={{ flexDirection: 'row', gap: spacing.md }}>
              <PoseFigure
                keypoints={item.target_keypoints}
                width={72}
                height={item.orientation === 'landscape' ? 54 : 96}
              />
              <View style={{ flex: 1, gap: spacing.xxs }}>
                <AppText variant="label">{item.title}</AppText>
                <AppText variant="caption" tone="secondary" numberOfLines={2}>{item.description}</AppText>
                {item.participants_max > 1 ? (
                  <AppText variant="caption" tone="secondary">{t('camera.twoPeopleShort')}</AppText>
                ) : null}
              </View>
            </View>
          </Card>
        )}
      />
    </SafeAreaView>
  );
}
