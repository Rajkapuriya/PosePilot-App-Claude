import Ionicons from '@expo/vector-icons/Ionicons';
import { Tabs } from 'expo-router/js-tabs';
import type { ComponentProps } from 'react';
import { useTranslation } from 'react-i18next';
import { View, type ColorValue } from 'react-native';

import { useTheme } from '@/theme';

type IconName = ComponentProps<typeof Ionicons>['name'];

function TabIcon({ name, color, size }: { name: IconName; color: ColorValue; size: number }) {
  return <Ionicons name={name} color={typeof color === 'string' ? color : undefined} size={size} />;
}

export default function TabLayout() {
  const { t } = useTranslation();
  const { colors } = useTheme();
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.accentSecondary,
        tabBarInactiveTintColor: colors.textSecondary,
        tabBarStyle: { backgroundColor: colors.bgSecondary, borderTopColor: colors.border },
        tabBarLabelStyle: { fontSize: 12 },
      }}
    >
      <Tabs.Screen name="index" options={{ title: t('tabs.home'), tabBarIcon: (p) => <TabIcon name="home-outline" {...p} /> }} />
      <Tabs.Screen name="explore" options={{ title: t('tabs.explore'), tabBarIcon: (p) => <TabIcon name="compass-outline" {...p} /> }} />
      <Tabs.Screen
        name="camera"
        options={{
          title: t('tabs.camera'),
          // Visually prominent, but keeps its text label and standard tab semantics.
          tabBarIcon: ({ size }) => (
            <View
              style={{
                width: 56,
                height: 56,
                marginTop: -20,
                borderRadius: 28,
                backgroundColor: colors.accent,
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <Ionicons name="camera" size={size + 4} color={colors.textOnAccent} />
            </View>
          ),
        }}
      />
      <Tabs.Screen
        name="collections"
        options={{ title: t('tabs.collections'), tabBarIcon: (p) => <TabIcon name="albums-outline" {...p} /> }}
      />
      <Tabs.Screen name="profile" options={{ title: t('tabs.profile'), tabBarIcon: (p) => <TabIcon name="person-outline" {...p} /> }} />
    </Tabs>
  );
}
