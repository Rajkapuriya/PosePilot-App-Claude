/**
 * Photoshoot studio: who (reference profile) → where (destination + scene analysis) →
 * style & options → credit cost → generate. One primary action at the bottom.
 */
import { router } from 'expo-router';
import { useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, ScrollView, View } from 'react-native';

import {
  AppText,
  Banner,
  Button,
  Card,
  Chip,
  CreditPill,
  ErrorState,
  LoadingState,
  RemoteImage,
  Screen,
} from '@/components';
import { useMeQuery } from '@/features/auth/authApi';
import { nextAttempt, type PhotoshootAttempt } from '@/features/studio/idempotency';
import {
  studioApi,
  useAppConfigQuery,
  useAnalyzeDestinationMutation,
  useCreateDestinationMutation,
  useCreatePhotoshootMutation,
  useCreditsQuery,
  useDestinationQuery,
  useDestinationsQuery,
  useGenerateMutation,
  useReferenceProfilesQuery,
  useStylesQuery,
} from '@/features/studio/studioApi';
import { UploadControls } from '@/features/studio/UploadControls';
import { useErrorMessage } from '@/hooks/useErrorMessage';
import type { PhotoshootIn } from '@/services/api/types';
import { useTheme } from '@/theme';

type Posture = 'any' | 'standing' | 'seated';
type Difficulty = 'easy' | 'medium' | 'hard';
const ACCESSIBILITY = ['wheelchair_friendly', 'low_mobility', 'no_arms_raised'] as const;
type AccessibilityTag = (typeof ACCESSIBILITY)[number];
const COUNTS = [2, 3, 4, 5, 6] as const;

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  const { spacing } = useTheme();
  return (
    <View style={{ gap: spacing.sm }}>
      <AppText variant="headline">{title}</AppText>
      {children}
    </View>
  );
}

function ChipRow({ children }: { children: React.ReactNode }) {
  const { spacing } = useTheme();
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs }}>{children}</View>;
}

export default function NewPhotoshootScreen() {
  const { t } = useTranslation();
  const { spacing } = useTheme();
  const errorMessage = useErrorMessage();

  const profiles = useReferenceProfilesQuery();
  const destinations = useDestinationsQuery();
  const styles = useStylesQuery();
  const credits = useCreditsQuery();
  const me = useMeQuery();
  const config = useAppConfigQuery();

  const [profileIds, setProfileIds] = useState<string[]>([]);
  const [destinationId, setDestinationId] = useState<string | null>(null);
  const [style, setStyle] = useState<PhotoshootIn['style']>('casual');
  const [posture, setPosture] = useState<Posture>('any');
  const [difficulty, setDifficulty] = useState<Difficulty>('hard');
  const [orientation, setOrientation] = useState<'portrait' | 'landscape'>('portrait');
  const [access, setAccess] = useState<AccessibilityTag[]>([]);
  const [count, setCount] = useState<number>(4);

  // Poll only while the scene analysis is running (read from cache to decide).
  const cachedDestination = studioApi.endpoints.destination.useQueryState(destinationId ?? '', {
    skip: !destinationId,
  });
  const destination = useDestinationQuery(destinationId ?? '', {
    skip: !destinationId,
    pollingInterval: cachedDestination.data?.analysis_status === 'pending' ? 2000 : 0,
  });
  const [createDestination] = useCreateDestinationMutation();
  const [analyze, analyzeState] = useAnalyzeDestinationMutation();
  const [createShoot, createState] = useCreatePhotoshootMutation();
  const [generate, generateState] = useGenerateMutation();
  // One idempotency key per Generate intent: retries after a network error reuse it.
  const attempt = useRef<PhotoshootAttempt | null>(null);

  const readyProfiles = (profiles.data ?? []).filter((p) => p.ready_image_count > 0);
  const analysis = destination.data?.analysis_status;
  const cost = count * (credits.data?.credits_per_preview ?? 1);
  const available = credits.data?.available ?? 0;
  const busy = createState.isLoading || generateState.isLoading;
  const canGenerate = profileIds.length > 0 && !!destinationId && analysis === 'ready' && available >= cost && !busy;

  const toggleProfile = (id: string) =>
    setProfileIds((prev) => (prev.includes(id) ? prev.filter((p) => p !== id) : [...prev, id].slice(-2)));

  const onGenerate = async () => {
    if (!destinationId) return;
    const body: PhotoshootIn = {
      destination_id: destinationId,
      reference_profile_ids: profileIds,
      participants: profileIds.length,
      style,
      posture: posture === 'any' ? null : posture,
      max_difficulty: difficulty,
      orientation,
      accessibility_tags: access,
      requested_count: count,
    };
    // Same options → same attempt (safe retry). Changed options → a new session and key.
    const current = nextAttempt(attempt.current, body);
    attempt.current = current;
    try {
      current.sessionId ??= (await createShoot(body).unwrap()).id;
      const job = await generate({ sessionId: current.sessionId, idempotencyKey: current.key }).unwrap();
      attempt.current = null;
      router.replace({ pathname: '/jobs/[id]', params: { id: job.id } });
    } catch {
      // Error is rendered from the mutation state below; the same key is reused on retry.
    }
  };

  if (profiles.isLoading || destinations.isLoading) return <Screen><LoadingState /></Screen>;
  if (profiles.error) return <Screen><ErrorState error={profiles.error} onRetry={profiles.refetch} /></Screen>;

  const submitError = generateState.error ?? createState.error;

  return (
    <Screen
      footer={
        <>
          <AppText tone="secondary" accessibilityLiveRegion="polite">
            {t('studio.costLine', { cost, available })}
          </AppText>
          {submitError ? <Banner kind="error" message={errorMessage(submitError)} /> : null}
          <Button
            testID="generate"
            label={t('studio.generate', { count })}
            loading={busy}
            disabled={!canGenerate}
            onPress={() => void onGenerate()}
          />
        </>
      }
    >
      <AppText variant="title">{t('studio.title')}</AppText>
      <CreditPill />
      {me.data && me.data.email && !me.data.email_verified && available === 0 ? (
        <Banner kind="info" message={t('studio.verifyForCredits')} />
      ) : null}
      <Banner kind="info" message={t('studio.aiDisclaimer')} />

      <Section title={t('studio.whoTitle')}>
        {readyProfiles.length === 0 ? (
          <AppText tone="secondary">{t('studio.noProfiles')}</AppText>
        ) : (
          <ChipRow>
            {readyProfiles.map((p) => (
              <Chip key={p.id} label={p.label} selected={profileIds.includes(p.id)} onPress={() => toggleProfile(p.id)} />
            ))}
          </ChipRow>
        )}
        <Button variant="ghost" label={t('studio.manageProfiles')} onPress={() => router.push('/references')} />
      </Section>

      <Section title={t('studio.whereTitle')}>
        {config.data?.scene_ai_trains_on_inputs ? (
          <>
            <Banner kind="warning" message={t('studio.freeAiNotice')} />
            <Button variant="ghost" label={t('studio.freeAiChange')} onPress={() => router.push('/settings/privacy')} />
          </>
        ) : null}
        <ScrollView horizontal contentContainerStyle={{ gap: spacing.sm }} showsHorizontalScrollIndicator={false}>
          {(destinations.data?.items ?? []).map((d) => (
            <Pressable
              key={d.id}
              accessibilityRole="radio"
              accessibilityState={{ selected: d.id === destinationId }}
              accessibilityLabel={d.name ?? t('studio.destinationUnnamed')}
              onPress={() => setDestinationId(d.id)}
              style={{ width: 96, opacity: d.id === destinationId ? 1 : 0.7 }}
            >
              <RemoteImage image={d.image} label={d.name ?? t('studio.destinationUnnamed')} aspectRatio={1} />
              {d.id === destinationId ? <AppText variant="caption">{`✓ ${t('studio.selected')}`}</AppText> : null}
            </Pressable>
          ))}
        </ScrollView>
        <UploadControls
          kind="destination"
          onUploaded={async (media) => {
            const dest = await createDestination({ mediaId: media.id }).unwrap();
            setDestinationId(dest.id);
            await analyze(dest.id);
          }}
        />
        {destinationId ? (
          <Card>
            {analysis === 'pending' || analyzeState.isLoading ? <LoadingState label={t('studio.analyzing')} /> : null}
            {analysis === 'ready' && destination.data?.analysis ? (
              <>
                <AppText>{destination.data.analysis.summary}</AppText>
                <Button
                  variant="ghost"
                  label={t('studio.viewAnalysis')}
                  onPress={() => router.push({ pathname: '/destinations/[id]', params: { id: destinationId } })}
                />
              </>
            ) : null}
            {analysis === 'none' || analysis === 'failed' ? (
              <>
                {analysis === 'failed' ? <Banner kind="warning" message={t('studio.analysisFailed')} /> : null}
                <Button variant="secondary" label={t('studio.analyze')} onPress={() => void analyze(destinationId)} />
              </>
            ) : null}
            {analyzeState.error ? <Banner kind="error" message={errorMessage(analyzeState.error)} /> : null}
          </Card>
        ) : null}
      </Section>

      <Section title={t('studio.styleTitle')}>
        <ChipRow>
          {(styles.data ?? []).map((s) => (
            <Chip
              key={s.slug}
              label={t(s.i18n_key)}
              selected={style === s.slug}
              onPress={() => setStyle(s.slug as PhotoshootIn['style'])}
            />
          ))}
        </ChipRow>
      </Section>

      <Section title={t('studio.optionsTitle')}>
        <AppText variant="label" tone="secondary">{t('studio.posture')}</AppText>
        <ChipRow>
          {(['any', 'standing', 'seated'] as const).map((p) => (
            <Chip key={p} label={t(`studio.postures.${p}`)} selected={posture === p} onPress={() => setPosture(p)} />
          ))}
        </ChipRow>
        <AppText variant="label" tone="secondary">{t('studio.accessibility')}</AppText>
        <ChipRow>
          {ACCESSIBILITY.map((tag) => (
            <Chip
              key={tag}
              label={t(`studio.access.${tag}`)}
              selected={access.includes(tag)}
              onPress={() => setAccess((prev) => (prev.includes(tag) ? prev.filter((x) => x !== tag) : [...prev, tag]))}
            />
          ))}
        </ChipRow>
        <AppText variant="label" tone="secondary">{t('studio.difficulty')}</AppText>
        <ChipRow>
          {(['easy', 'medium', 'hard'] as const).map((d) => (
            <Chip key={d} label={t(`studio.difficulties.${d}`)} selected={difficulty === d} onPress={() => setDifficulty(d)} />
          ))}
        </ChipRow>
        <AppText variant="label" tone="secondary">{t('studio.orientation')}</AppText>
        <ChipRow>
          {(['portrait', 'landscape'] as const).map((o) => (
            <Chip key={o} label={t(`studio.orientations.${o}`)} selected={orientation === o} onPress={() => setOrientation(o)} />
          ))}
        </ChipRow>
        <AppText variant="label" tone="secondary">{t('studio.count')}</AppText>
        <ChipRow>
          {COUNTS.map((n) => (
            <Chip key={n} label={String(n)} selected={count === n} onPress={() => setCount(n)} />
          ))}
        </ChipRow>
      </Section>
    </Screen>
  );
}
