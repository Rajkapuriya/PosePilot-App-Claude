/** Live guided camera: overlay, one instruction at a time, voice, haptics, timer, auto-capture. */
import Ionicons from '@expo/vector-icons/Ionicons';
import * as Haptics from 'expo-haptics';
import { useKeepAwake } from 'expo-keep-awake';
import { router, useFocusEffect } from 'expo-router';
import { Accelerometer } from 'expo-sensors';
import * as Speech from 'expo-speech';
import { useCallback, useEffect, useRef, useState, type ComponentProps } from 'react';
import { useTranslation } from 'react-i18next';
import { AppState, Pressable, StyleSheet, View, type LayoutChangeEvent } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Camera, CommonResolutions, useCameraDevice, usePhotoOutput } from 'react-native-vision-camera';

import { AppText, Button } from '@/components';
import { preferences } from '@/services/storage/preferences';

import { useCameraHealth } from './cameraHealth';
import type { TakenPhoto } from './CaptureReview';
import { rollDegrees } from './guidance';
import { mirror, visibleCount } from './pose';
import { guidedTarget, type OfflinePose } from './offlinePoses';
import { PoseOverlay } from './PoseOverlay';
import { useGuidance } from './useGuidance';
import { usePoseFrames } from './usePoseFrames';

type Mode = 'solo' | 'tripod';
const TIMERS = [0, 3, 5, 10] as const;
const LEVEL_TOLERANCE = 3;

function HudButton({ icon, label, on, onPress }: {
  icon: ComponentProps<typeof Ionicons>['name'];
  label: string;
  on?: boolean;
  onPress(): void;
}) {
  return (
    <Pressable
      accessibilityRole={on === undefined ? 'button' : 'switch'}
      accessibilityLabel={label}
      accessibilityState={on === undefined ? undefined : { checked: on }}
      onPress={onPress}
      style={styles.hudButton}
    >
      <Ionicons name={icon} size={22} color="#FFFFFF" />
      <AppText variant="caption" style={styles.white} numberOfLines={1}>{label}</AppText>
    </Pressable>
  );
}

export function GuidedCamera({ pose, onPhoto }: { pose: OfflinePose; onPhoto(photo: TakenPhoto): void }) {
  const { t } = useTranslation();
  const insets = useSafeAreaInsets();
  useKeepAwake();

  const [facing, setFacing] = useState<'back' | 'front'>('back');
  const [mode, setMode] = useState<Mode>('solo');
  const [timer, setTimer] = useState<number>(0);
  // undefined until used: asking for torch before the camera runs (or without a flash) is an error.
  const [torch, setTorch] = useState<boolean | undefined>(undefined);
  const [voice, setVoice] = useState(() => preferences.isVoiceOn());
  const [haptics, setHaptics] = useState(() => preferences.isHapticsOn());
  const [auto, setAuto] = useState(false); // always opt-in
  const [grid, setGrid] = useState(true);
  const [focused, setFocused] = useState(false);
  const [size, setSize] = useState({ width: 0, height: 0 });
  const [countdown, setCountdown] = useState(0);
  const [roll, setRoll] = useState(0);
  const [foreground, setForeground] = useState(true);
  const [captureFailed, setCaptureFailed] = useState(false);
  const [analysisWaitOver, setAnalysisWaitOver] = useState(false);
  const busy = useRef(false);
  const tick = useRef<ReturnType<typeof setInterval> | null>(null);

  const device = useCameraDevice(facing);
  const photoOutput = usePhotoOutput({ targetResolution: CommonResolutions.UHD_4_3, quality: 0.92 });
  const { pose: target, upperOnly } = guidedTarget(pose);

  const { view, onResult } = useGuidance({
    target,
    upperOnly,
    allowMirror: facing === 'front',
    voice,
    haptics,
    auto: auto && countdown === 0,
    paused: !focused,
    onAutoCapture: () => void capture('auto'),
  });
  const { support, frameOutput } = usePoseFrames(onResult);
  const framesPossible = support === 'ready' && target !== null;
  // Wait briefly for the pose model so the camera is configured once, not twice.
  const settled = support !== 'loading' || target === null || analysisWaitOver;
  const isActive = focused && foreground;
  const { health, retry, handlers } = useCameraHealth(isActive && settled, framesPossible);
  const liveOn = framesPossible && !health.framesOff;

  useFocusEffect(
    useCallback(() => {
      setFocused(true);
      return () => {
        setFocused(false);
        void Speech.stop();
        if (tick.current) clearInterval(tick.current);
        tick.current = null;
        setCountdown(0);
      };
    }, []),
  );

  useEffect(() => {
    const timer = setTimeout(() => setAnalysisWaitOver(true), 4000);
    // Android takes the camera away from background apps; release it and reopen on return.
    const subscription = AppState.addEventListener('change', (s) => setForeground(s === 'active'));
    return () => {
      clearTimeout(timer);
      subscription.remove();
    };
  }, []);

  useEffect(() => {
    Accelerometer.setUpdateInterval(200);
    const subscription = Accelerometer.addListener(({ x, y }) => setRoll(rollDegrees(x, y)));
    return () => subscription.remove();
  }, []);

  async function capture(trigger: 'manual' | 'timer' | 'auto') {
    if (busy.current) return;
    busy.current = true;
    setCaptureFailed(false);
    try {
      const file = await photoOutput.capturePhotoToFile({ flashMode: 'off' }, {});
      if (haptics) void Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium);
      const g = view.guidance;
      const joints = view.live ? visibleCount(view.live) : 0;
      onPhoto({
        uri: file.filePath.startsWith('file://') ? file.filePath : `file://${file.filePath}`,
        mode: trigger,
        alignment:
          liveOn && g.score !== null && g.state !== 'notVisible'
            ? { score: g.score, state: g.state, visible_joints: joints, mode }
            : null,
      });
    } catch (error) {
      if (__DEV__) console.warn('Photo capture failed:', (error as Error)?.message);
      setCaptureFailed(true);
    } finally {
      busy.current = false;
    }
  }

  const onShutter = () => {
    if (tick.current) {
      clearInterval(tick.current);
      tick.current = null;
      setCountdown(0);
      return;
    }
    if (timer === 0) {
      void capture('manual');
      return;
    }
    let left = timer;
    setCountdown(left);
    tick.current = setInterval(() => {
      left -= 1;
      setCountdown(left);
      if (left > 0) {
        if (voice) Speech.speak(String(left));
        return;
      }
      if (tick.current) clearInterval(tick.current);
      tick.current = null;
      void capture('timer');
    }, 1000);
  };

  const selectMode = () => {
    const next: Mode = mode === 'solo' ? 'tripod' : 'solo';
    setMode(next);
    if (next === 'tripod') {
      // Hands-free defaults: voice on and a long timer; auto-capture still has to be chosen.
      setVoice(true);
      setTimer(10);
    } else {
      setTimer(0);
    }
  };

  const g = view.guidance;
  let status = t(`camera.msg.${g.message}`);
  if (target === null) status = t('camera.twoPeople');
  else if (support === 'unsupported' || health.framesOff) status = t('camera.unsupported');
  else if (support === 'loading') status = t('camera.loading');
  const icon = !liveOn ? 'ℹ' : g.state === 'hold' ? '✓' : g.state === 'almost' ? '◐' : '➜';
  const level = roll <= LEVEL_TOLERANCE || Math.abs(roll - 90) <= LEVEL_TOLERANCE;

  return (
    <View style={[styles.root, { paddingTop: insets.top, paddingBottom: insets.bottom }]}>
      <View style={styles.row}>
        <HudButton icon="close" label={t('common.back')} onPress={() => router.back()} />
        <HudButton icon={mode === 'solo' ? 'person' : 'easel'} label={t(`camera.mode.${mode}`)} onPress={selectMode} />
        <HudButton
          icon="timer"
          label={timer ? t('camera.timerOn', { seconds: timer }) : t('camera.timerOff')}
          onPress={() => setTimer(TIMERS[(TIMERS.indexOf(timer as (typeof TIMERS)[number]) + 1) % TIMERS.length])}
        />
        <HudButton
          icon="camera-reverse"
          label={t('camera.flip')}
          onPress={() => {
            setTorch(undefined);
            setFacing(facing === 'back' ? 'front' : 'back');
            retry(); // a different camera: forget the previous one's state
          }}
        />
        {device?.hasTorch ? (
          <HudButton icon="flashlight" label={t('camera.torch')} on={!!torch} onPress={() => setTorch(!torch)} />
        ) : null}
      </View>

      <View
        style={styles.preview}
        onLayout={(e: LayoutChangeEvent) =>
          setSize({ width: e.nativeEvent.layout.width, height: e.nativeEvent.layout.height })
        }
      >
        {device && settled ? (
          <Camera
            key={health.attempt}
            style={StyleSheet.absoluteFill}
            device={device}
            isActive={isActive}
            outputs={liveOn ? [photoOutput, frameOutput] : [photoOutput]}
            torchMode={health.running && torch !== undefined ? (torch ? 'on' : 'off') : undefined}
            // Explicit: with 'auto', Android reports front-camera frames as not mirrored.
            mirrorMode={facing === 'front' ? 'on' : 'off'}
            orientationSource="device"
            enableNativeZoomGesture
            enableNativeTapToFocusGesture
            {...handlers}
          />
        ) : null}
        <PoseOverlay
          target={target && g.mirrored ? mirror(target) : target}
          live={liveOn ? view.live : null}
          width={size.width}
          height={size.height}
          flip={view.flip}
          good={g.state === 'hold'}
          showGrid={grid}
        />
        {health.failed ? (
          <View style={[styles.centre, styles.scrim]} accessibilityLiveRegion="assertive">
            <AppText style={styles.white}>{t(device ? 'camera.noCamera' : 'camera.noDevice')}</AppText>
            {/* The technical reason is for testers; release builds show only the message above. */}
            {__DEV__ ? (
              <AppText variant="caption" style={styles.white}>
                {health.lastError ?? (device ? 'The camera did not start in time.' : 'No camera was found.')}
              </AppText>
            ) : null}
            <Button label={t('common.retry')} onPress={retry} />
          </View>
        ) : health.interrupted ? (
          <View style={[styles.centre, styles.scrim]} accessibilityLiveRegion="polite">
            <AppText style={styles.white}>{t('camera.interrupted')}</AppText>
          </View>
        ) : null}
        {countdown > 0 ? (
          <View style={styles.centre} pointerEvents="none">
            <AppText style={styles.countdown} accessibilityLiveRegion="assertive">{String(countdown)}</AppText>
          </View>
        ) : null}
      </View>

      <View
        testID="guidance"
        accessible
        // With voice on, the spoken guidance would otherwise be announced twice.
        accessibilityLiveRegion={voice ? 'none' : 'polite'}
        style={[styles.pill, g.state === 'hold' && liveOn ? styles.pillGood : null]}
      >
        <AppText variant="headline" style={styles.white}>{`${icon} ${status}`}</AppText>
        {captureFailed ? (
          <AppText variant="caption" style={styles.white}>{t('camera.captureFailed')}</AppText>
        ) : null}
        {liveOn && view.light ? (
          <AppText variant="caption" style={styles.white}>{t(`camera.light.${view.light}`)}</AppText>
        ) : null}
        {!level ? <AppText variant="caption" style={styles.white}>{t('camera.levelPhone')}</AppText> : null}
        {view.auto.kind === 'counting' ? (
          <AppText variant="caption" style={styles.white}>{t('camera.autoSoon')}</AppText>
        ) : null}
        {!liveOn
          ? pose.guidance.subject_steps.map((step, i) => (
              <AppText key={i} variant="caption" style={styles.white}>{`${i + 1}. ${step}`}</AppText>
            ))
          : null}
      </View>

      <View style={styles.row}>
        <HudButton
          icon={voice ? 'volume-high' : 'volume-mute'}
          label={t('camera.voice')}
          on={voice}
          onPress={() => {
            preferences.setVoiceOn(!voice);
            if (voice) void Speech.stop();
            setVoice(!voice);
          }}
        />
        <HudButton
          icon="pulse"
          label={t('camera.haptics')}
          on={haptics}
          onPress={() => {
            preferences.setHapticsOn(!haptics);
            setHaptics(!haptics);
          }}
        />
        <Pressable
          testID="shutter"
          accessibilityRole="button"
          accessibilityLabel={countdown > 0 ? t('common.cancel') : t('camera.shutter')}
          onPress={onShutter}
          style={styles.shutter}
        />
        <HudButton icon="grid" label={t('camera.grid')} on={grid} onPress={() => setGrid(!grid)} />
        {liveOn ? (
          <HudButton icon="sparkles" label={t('camera.auto')} on={auto} onPress={() => setAuto(!auto)} />
        ) : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#000000' },
  row: { flexDirection: 'row', justifyContent: 'space-around', alignItems: 'center', paddingVertical: 4 },
  hudButton: { minWidth: 56, minHeight: 48, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 4 },
  white: { color: '#FFFFFF' },
  preview: { width: '100%', aspectRatio: 3 / 4, overflow: 'hidden', backgroundColor: '#111111' },
  centre: { ...StyleSheet.absoluteFill, alignItems: 'center', justifyContent: 'center', padding: 24, gap: 12 },
  scrim: { backgroundColor: 'rgba(0,0,0,0.75)' },
  countdown: { color: '#FFFFFF', fontSize: 96, lineHeight: 110, fontWeight: '700' },
  pill: { flex: 1, margin: 8, padding: 12, borderRadius: 16, backgroundColor: '#161922', justifyContent: 'center' },
  pillGood: { backgroundColor: '#14532D' },
  shutter: { width: 72, height: 72, borderRadius: 36, backgroundColor: '#FFFFFF', borderWidth: 6, borderColor: '#A78BFA' },
});
