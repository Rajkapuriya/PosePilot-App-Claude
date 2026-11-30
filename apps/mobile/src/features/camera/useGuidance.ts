/** Turns per-frame keypoints into guidance state, speech, haptics and auto-capture. */
import * as Haptics from 'expo-haptics';
import * as Speech from 'expo-speech';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';

import {
  INITIAL_GUIDANCE,
  lightTip,
  nextAuto,
  nextGuidance,
  shouldSpeak,
  type AutoPhase,
  type Guidance,
  type LightTip,
  type SpeechState,
} from './guidance';
import { decodeMoveNet, PoseSmoother } from './movenet';
import { visibleCount, type Pose } from './pose';
import type { FrameResult } from './usePoseFrames';

const SPEECH_LANGUAGE: Record<string, string> = { en: 'en-IN', hi: 'hi-IN', gu: 'gu-IN' };

export interface GuidanceView {
  guidance: Guidance;
  live: Pose | null;
  light: LightTip | null;
  auto: AutoPhase;
  flip: boolean; // preview is mirrored relative to the analysed pixels
}

const INITIAL: GuidanceView = {
  guidance: INITIAL_GUIDANCE,
  live: null,
  light: null,
  auto: { kind: 'idle' },
  flip: false,
};

export interface GuidanceOptions {
  target: Pose | null;
  upperOnly: boolean;
  allowMirror: boolean;
  voice: boolean;
  haptics: boolean;
  auto: boolean;
  paused: boolean;
  onAutoCapture(): void;
}

export function useGuidance(options: GuidanceOptions) {
  const { t, i18n } = useTranslation();
  const [view, setView] = useState<GuidanceView>(INITIAL);
  const language = i18n.language;

  // Everything the frame callback needs, refreshed after each render so the callback stays stable
  // (it is captured by the camera worklet and must not change on every frame).
  const ctx = useRef({ options, language, t });
  useEffect(() => {
    ctx.current = { options, language, t };
  });
  const run = useRef({
    view: INITIAL,
    smoother: new PoseSmoother(),
    speech: { lastKey: null, lastAt: 0 } as SpeechState,
  });

  useEffect(
    () => () => {
      void Speech.stop();
    },
    [],
  );

  const onResult = useCallback((r: FrameResult) => {
    const { options: o, language: lang, t: translate } = ctx.current;
    if (o.paused || !o.target) return;
    const s = run.current;
    const now = Date.now();
    const live = s.smoother.next(decodeMoveNet(r.output, r.width, r.height), now);
    const prev = s.view.guidance;
    const guidance = nextGuidance(prev, {
      now,
      live,
      target: o.target,
      upperOnly: o.upperOnly,
      allowMirror: o.allowMirror,
    });

    if (o.voice && shouldSpeak(s.speech, guidance.message, now)) {
      s.speech = { lastKey: guidance.message, lastAt: now };
      void Speech.stop();
      Speech.speak(translate(`camera.msg.${guidance.message}`), {
        language: SPEECH_LANGUAGE[lang] ?? 'en-IN',
      });
    }
    if (o.haptics && guidance.state !== prev.state) {
      if (guidance.state === 'almost') void Haptics.selectionAsync();
      if (guidance.state === 'hold') void Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
    }
    const step = nextAuto(s.view.auto, o.auto, guidance.state, now);
    s.view = {
      guidance,
      live: visibleCount(live) >= 4 ? live : null,
      light: lightTip(guidance.state === 'notVisible' ? null : r.lumaCentre, r.lumaEdge),
      auto: step.phase,
      flip: r.mirrored,
    };
    setView(s.view);
    if (step.fire) o.onAutoCapture();
  }, []);

  return { view, onResult };
}
