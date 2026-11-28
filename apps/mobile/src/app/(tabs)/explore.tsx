import { useTranslation } from 'react-i18next';

import { EmptyState, Screen } from '@/components';

/** Pose library lands in Phase 2; until then an honest empty state (no dead controls). */
export default function ExploreScreen() {
  const { t } = useTranslation();
  return (
    <Screen>
      <EmptyState title={t('placeholders.exploreTitle')} body={t('placeholders.exploreBody')} />
    </Screen>
  );
}
