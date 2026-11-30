import { useTranslation } from 'react-i18next';
import { ActivityIndicator, View } from 'react-native';

import { AppText, Banner, Button, EmptyState, Screen } from '@/components';
import { useRevokeSessionMutation, useSessionsQuery } from '@/features/auth/authApi';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import { useTheme } from '@/theme';

export default function SessionsScreen() {
  const { t, i18n } = useTranslation();
  const { colors, spacing, radii } = useTheme();
  const errorMessage = useErrorMessage();
  const sessions = useSessionsQuery();
  const [revoke, revokeState] = useRevokeSessionMutation();
  const formatDate = (iso: string) =>
    new Intl.DateTimeFormat(i18n.language, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(iso));

  return (
    <Screen>
      <AppText variant="title">{t('sessions.title')}</AppText>
      {sessions.isLoading ? <ActivityIndicator accessibilityLabel={t('common.loading')} /> : null}
      {sessions.error ? (
        <>
          <Banner kind="error" message={errorMessage(sessions.error)} />
          <Button label={t('common.retry')} onPress={() => sessions.refetch()} />
        </>
      ) : null}
      {revokeState.error ? <Banner kind="error" message={errorMessage(revokeState.error)} /> : null}
      {sessions.data && sessions.data.length <= 1 ? <EmptyState title="" body={t('sessions.empty')} /> : null}
      {sessions.data?.map((s) => (
        <View key={s.id} style={{ padding: spacing.md, borderRadius: radii.md, backgroundColor: colors.bgSecondary, gap: spacing.xs }}>
          <AppText variant="label">
            {s.device_name ?? t('sessions.unknownDevice')}
            {s.current ? ` · ${t('sessions.thisDevice')}` : ''}
          </AppText>
          <AppText variant="caption" tone="secondary">
            {t('sessions.lastActive', { date: formatDate(s.last_used_at) })}
          </AppText>
          {!s.current ? (
            <Button variant="secondary" label={t('sessions.revoke')} onPress={() => revoke(s.id)} />
          ) : null}
        </View>
      ))}
    </Screen>
  );
}
