import * as WebBrowser from 'expo-web-browser';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ActivityIndicator, Switch, View } from 'react-native';

import { AppText, Banner, Button } from '@/components';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import type { ConsentPurpose, ConsentState, ConsentSummary } from '@/services/api/types';
import { useTheme } from '@/theme';

import { diffConsents } from './consentDiff';
import { useConsentsQuery, useUpdateConsentsMutation } from './privacyApi';

/** Research consent is a separate, explicitly opt-in purpose and is never pre-selected. */
const ORDER: ConsentPurpose[] = [
  'terms_of_service',
  'privacy_policy',
  'image_processing',
  'ai_generation',
  'analytics',
  'marketing',
  'research',
];

export function ConsentForm({ onSaved }: { onSaved?: () => void }) {
  const { t } = useTranslation();
  const { spacing } = useTheme();
  const errorMessage = useErrorMessage();
  const consents = useConsentsQuery();

  if (consents.isLoading) return <ActivityIndicator accessibilityLabel={t('common.loading')} />;
  if (consents.error || !consents.data) {
    return (
      <View style={{ gap: spacing.md }}>
        <Banner kind="error" message={errorMessage(consents.error)} />
        <Button label={t('common.retry')} onPress={() => consents.refetch()} />
      </View>
    );
  }
  // Re-keying on server data re-seeds the editable choices whenever the server state changes.
  return <ConsentChoices key={JSON.stringify(consents.data)} summary={consents.data} onSaved={onSaved} />;
}

function ConsentChoices({ summary, onSaved }: { summary: ConsentSummary; onSaved?: () => void }) {
  const { t } = useTranslation();
  const { colors, spacing, radii } = useTheme();
  const errorMessage = useErrorMessage();
  const [save, saveState] = useUpdateConsentsMutation();
  const [choices, setChoices] = useState<Record<string, boolean>>(() =>
    Object.fromEntries(summary.consents.map((c) => [c.purpose, c.granted && !c.reconsent_required])),
  );
  const states = useMemo(() => {
    const byPurpose = new Map(summary.consents.map((c) => [c.purpose, c]));
    return ORDER.map((p) => byPurpose.get(p)).filter((c): c is ConsentState => !!c);
  }, [summary]);

  const requiredMissing = states.some((s) => s.required && !choices[s.purpose]);
  const onSubmit = async () => {
    const changes = diffConsents(states, choices);
    if (changes.length === 0) {
      onSaved?.();
      return;
    }
    const ok = await save(changes)
      .unwrap()
      .then(() => true)
      .catch(() => false);
    if (ok) onSaved?.();
  };

  return (
    <View style={{ gap: spacing.md }}>
      {saveState.error ? <Banner kind="error" message={errorMessage(saveState.error)} /> : null}
      {states.map((s) => (
        <View
          key={s.purpose}
          style={{ gap: spacing.xs, padding: spacing.md, borderRadius: radii.md, backgroundColor: colors.bgSecondary }}
        >
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: spacing.sm }}>
            <View style={{ flex: 1, gap: spacing.xxs }}>
              <AppText variant="caption" tone={s.required ? 'accent' : 'secondary'}>
                {s.required ? t('consent.required') : t('consent.optional')}
              </AppText>
              <AppText>{t(`consent.${s.purpose}`)}</AppText>
            </View>
            <Switch
              testID={`consent-${s.purpose}`}
              accessibilityLabel={t(`consent.${s.purpose}`)}
              value={choices[s.purpose] ?? false}
              onValueChange={(v) => setChoices((prev) => ({ ...prev, [s.purpose]: v }))}
              trackColor={{ true: colors.accent, false: colors.border }}
            />
          </View>
          {s.current_document ? (
            <>
              {s.current_document.is_draft ? (
                <AppText variant="caption" tone="secondary">
                  {t('consent.draftNotice')}
                </AppText>
              ) : null}
              <Button
                variant="ghost"
                label={`${t('consent.readDocument')}: ${s.current_document.title}`}
                onPress={() => WebBrowser.openBrowserAsync(s.current_document!.url)}
              />
            </>
          ) : null}
        </View>
      ))}
      <Button
        testID="consent-save"
        label={t('consent.save')}
        disabled={requiredMissing}
        loading={saveState.isLoading}
        onPress={onSubmit}
      />
    </View>
  );
}
