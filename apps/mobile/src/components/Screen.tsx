import type { ReactNode } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { useTheme } from '@/theme';

import { AppText } from './AppText';

export function Screen({ children, scroll = true, footer }: { children: ReactNode; scroll?: boolean; footer?: ReactNode }) {
  const { colors, spacing } = useTheme();
  const content = <View style={{ gap: spacing.lg, padding: spacing.lg }}>{children}</View>;
  return (
    <SafeAreaView style={[styles.fill, { backgroundColor: colors.bgPrimary }]} edges={['top', 'left', 'right']}>
      <KeyboardAvoidingView style={styles.fill} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        {scroll ? (
          <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={styles.grow}>
            {content}
          </ScrollView>
        ) : (
          <View style={styles.fill}>{content}</View>
        )}
        {footer ? <View style={{ padding: spacing.lg, gap: spacing.sm }}>{footer}</View> : null}
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

export function EmptyState({ title, body }: { title: string; body: string }) {
  const { spacing } = useTheme();
  return (
    <View style={{ gap: spacing.xs, paddingVertical: spacing.xl, alignItems: 'center' }}>
      <AppText variant="headline" style={{ textAlign: 'center' }}>
        {title}
      </AppText>
      <AppText tone="secondary" style={{ textAlign: 'center' }}>
        {body}
      </AppText>
    </View>
  );
}

const styles = StyleSheet.create({ fill: { flex: 1 }, grow: { flexGrow: 1 } });
