import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';

import { AppText, Banner, Card, Chip } from '@/components';
import type { PoseInstructions } from '@/services/api/types';
import { useTheme } from '@/theme';

/** Structured, schema-validated instructions with Subject / Photographer tabs. */
function Steps({ items }: { items: string[] }) {
  const { spacing } = useTheme();
  return (
    <View style={{ gap: spacing.xs }}>
      {items.map((text, i) => (
        <AppText key={i}>{`${i + 1}. ${text}`}</AppText>
      ))}
    </View>
  );
}

export function InstructionsView({ instructions }: { instructions: PoseInstructions }) {
  const { t, i18n } = useTranslation();
  const { spacing } = useTheme();
  const [tab, setTab] = useState<'subject' | 'photographer'>('subject');
  const cam = instructions.camera;
  return (
    <View style={{ gap: spacing.md }}>
      {instructions.locale !== i18n.language ? (
        <Banner kind="info" message={t('pose.englishOnly')} />
      ) : null}
      <AppText tone="secondary">{instructions.summary}</AppText>
      <View style={{ flexDirection: 'row', gap: spacing.xs }} accessibilityRole="tablist">
        <Chip label={t('pose.subjectTab')} selected={tab === 'subject'} onPress={() => setTab('subject')} />
        <Chip label={t('pose.photographerTab')} selected={tab === 'photographer'} onPress={() => setTab('photographer')} />
      </View>
      <Steps items={tab === 'subject' ? instructions.subject_steps : instructions.photographer_steps} />
      <Card>
        <AppText variant="label">{t('pose.cameraSetup')}</AppText>
        <AppText tone="secondary">
          {t('pose.cameraLine', {
            orientation: t(`studio.orientations.${cam.orientation}`),
            height: t(`pose.heights.${cam.height}`),
            zoom: cam.zoom,
            framing: t(`pose.framings.${cam.framing}`),
          })}
        </AppText>
      </Card>
      {instructions.lighting_tip ? <Banner kind="info" message={instructions.lighting_tip} /> : null}
      {instructions.common_mistakes.length ? (
        <View style={{ gap: spacing.xs }}>
          <AppText variant="label">{t('pose.mistakes')}</AppText>
          {instructions.common_mistakes.map((m, i) => (
            <AppText key={i} tone="secondary">{`✗ ${m}`}</AppText>
          ))}
        </View>
      ) : null}
      {instructions.safety_notes.map((note, i) => (
        <Banner key={i} kind="warning" message={note} />
      ))}
      <AppText variant="caption" tone="secondary">
        {t('pose.setupTime', { minutes: instructions.estimated_setup_minutes })}
      </AppText>
    </View>
  );
}

