import { useTranslation } from 'react-i18next';

import { EmptyState, Screen } from '@/components';

export default function CollectionsScreen() {
  const { t } = useTranslation();
  return (
    <Screen>
      <EmptyState title={t('placeholders.collectionsTitle')} body={t('placeholders.collectionsBody')} />
    </Screen>
  );
}
