/**
 * On-device pose estimation. Frames are resized and analysed on the camera thread and disposed
 * immediately: no frame, crop or thumbnail is stored, uploaded or handed to JavaScript — only 17
 * keypoints and two brightness averages.
 */
import { useCallback } from 'react';
import { useTensorflowModel } from 'react-native-fast-tflite';
import { useFrameOutput, type CameraFrameOutput, type Frame } from 'react-native-vision-camera';
import { isResizerAvailable, useResizer } from 'react-native-vision-camera-resizer';
import { scheduleOnRN } from 'react-native-worklets';

import { MODEL_SIZE } from './movenet';

// eslint-disable-next-line @typescript-eslint/no-require-imports -- Metro asset reference
const MODEL = require('../../../assets/models/movenet_singlepose_lightning_int8.tflite') as number;

const MIN_INTERVAL_MS = 80; // at most ~12 Hz
const FRAME_SIZE = { width: 480, height: 640 }; // 3:4, upright

export interface FrameResult {
  output: number[]; // 51 values
  width: number;
  height: number;
  mirrored: boolean;
  lumaCentre: number;
  lumaEdge: number;
  inferenceMs: number;
}

export type PoseSupport = 'loading' | 'ready' | 'unsupported';

interface WorkletState {
  __ppNext?: number;
}

/** `onResult` must be stable (useCallback): it is captured by the camera worklet. */
export function usePoseFrames(onResult: (r: FrameResult) => void): {
  support: PoseSupport;
  frameOutput: CameraFrameOutput;
} {
  const plugin = useTensorflowModel(MODEL, []);
  const { resizer, state } = useResizer({
    width: MODEL_SIZE,
    height: MODEL_SIZE,
    channelOrder: 'rgb',
    dataType: 'uint8',
    pixelLayout: 'interleaved',
    scaleMode: 'contain',
  });
  const model = plugin.model;

  const onFrame = useCallback(
    (frame: Frame) => {
      'worklet';
      try {
        if (!resizer || !model) return;
        const shared = globalThis as unknown as WorkletState;
        const started = Date.now();
        if (started < (shared.__ppNext ?? 0)) return;
        const resized = resizer.resize(frame);
        try {
          const pixels = resized.getPixelBuffer();
          const outputs = model.runSync([pixels]);
          const raw = new Float32Array(outputs[0]);
          const output: number[] = [];
          for (let i = 0; i < 51; i++) output.push(raw[i]);

          // Sparse brightness samples: centre area (subject) vs the rest.
          const rgb = new Uint8Array(pixels);
          let centre = 0;
          let centreN = 0;
          let edge = 0;
          let edgeN = 0;
          const pad = frame.width < frame.height ? ((1 - frame.width / frame.height) / 2) * 192 : 0;
          for (let y = 4; y < 192; y += 8) {
            for (let x = Math.ceil(pad) + 2; x < 192 - pad - 2; x += 8) {
              const i = (y * 192 + x) * 3;
              const luma = 0.299 * rgb[i] + 0.587 * rgb[i + 1] + 0.114 * rgb[i + 2];
              if (x > 72 && x < 120 && y > 40 && y < 150) {
                centre += luma;
                centreN++;
              } else {
                edge += luma;
                edgeN++;
              }
            }
          }
          const inferenceMs = Date.now() - started;
          // Adapt to slow or hot devices: never use more than about half the time budget.
          shared.__ppNext = started + Math.max(MIN_INTERVAL_MS, inferenceMs * 2);
          scheduleOnRN(onResult, {
            output,
            width: frame.width,
            height: frame.height,
            mirrored: frame.isMirrored,
            lumaCentre: centre / Math.max(centreN, 1),
            lumaEdge: edge / Math.max(edgeN, 1),
            inferenceMs,
          });
        } finally {
          resized.dispose();
        }
      } finally {
        frame.dispose();
      }
    },
    [model, onResult, resizer],
  );

  const frameOutput = useFrameOutput({
    targetResolution: FRAME_SIZE,
    pixelFormat: 'yuv',
    enablePhysicalBufferRotation: true, // MoveNet expects an upright person
    dropFramesWhileBusy: true,
    onFrame,
    onFrameDropped: ignoreDropped,
  });

  let support: PoseSupport = 'loading';
  if (plugin.state === 'error' || state === 'error' || !isResizerAvailable()) support = 'unsupported';
  else if (plugin.state === 'loaded' && state === 'ready') support = 'ready';

  return { support, frameOutput };
}

// Dropping frames while inference runs is expected; don't spam the log.
function ignoreDropped() {}
