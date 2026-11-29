import { useTranslation } from 'react-i18next';
import { ActivityIndicator, View } from 'react-native';

import { useErrorMessage } from '@/hooks/useErrorMessage';
import { useTheme } from '@/theme';

import { Banner } from './Banner';
import { Button } from './Button';

export function LoadingState({ label }: { label?: string }) {
  const { t } = useTranslation();
  const { colors, spacing } = useTheme();
  return (
    <View
      style={{ padding: spacing.xl, alignItems: 'center' }}
      accessible
      accessibilityLabel={label ?? t('common.loading')}
    >
      <ActivityIndicator color={colors.accentSecondary} />
    </View>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { t } = useTranslation();
  const message = useErrorMessage();
  const { spacing } = useTheme();
  return (
    <View style={{ gap: spacing.sm }}>
      <Banner kind="error" message={message(error)} />
      {onRetry ? <Button variant="secondary" label={t('common.retry')} onPress={onRetry} /> : null}
    </View>
  );
}
