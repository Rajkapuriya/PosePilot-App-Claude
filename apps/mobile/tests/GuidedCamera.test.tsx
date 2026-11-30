import { act, fireEvent, render, screen } from '@testing-library/react-native';
import * as Speech from 'expo-speech';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { Provider } from 'react-redux';

import GuidedScreen from '@/app/guided/[slug]';
import { guidedTarget, offlinePose } from '@/features/camera/offlinePoses';
import type { FrameResult } from '@/features/camera/usePoseFrames';
import '@/i18n';
import { makeStore } from '@/store';

interface CameraProps {
  outputs: unknown[];
  isActive: boolean;
  torchMode?: string;
  mirrorMode?: string;
  onStarted(): void;
  onStopped(): void;
  onError(e: Error): void;
  onInterruptionStarted(): void;
  onInterruptionEnded(): void;
}

const mockState = {
  hasPermission: true,
  canRequest: true,
  hasDevice: true,
  support: 'ready' as 'ready' | 'unsupported' | 'loading',
  slug: 'hands-on-hips',
  deliver: null as null | ((r: FrameResult) => void),
  request: jest.fn(),
  capture: jest.fn(() => Promise.resolve({ filePath: '/tmp/p.jpg', width: 3024, height: 4032 })),
  camera: {} as CameraProps,
  deleted: [] as string[],
};

jest.mock('react-native-vision-camera', () => ({
  Camera: (p: CameraProps) => {
    mockState.camera = p;
    return null;
  },
  CommonResolutions: { UHD_4_3: { width: 3024, height: 4032 } },
  useCameraDevice: () => (mockState.hasDevice ? { id: 'back', hasTorch: true } : undefined),
  useCameraPermission: () => ({
    hasPermission: mockState.hasPermission,
    canRequestPermission: mockState.canRequest,
    requestPermission: mockState.request,
  }),
  usePhotoOutput: () => ({ kind: 'photo', capturePhotoToFile: mockState.capture }),
}));
jest.mock('@/features/camera/usePoseFrames', () => ({
  usePoseFrames: (onResult: (r: FrameResult) => void) => {
    mockState.deliver = onResult;
    return { support: mockState.support, frameOutput: { kind: 'frames' } };
  },
}));
jest.mock('expo-router', () => {
  const { useEffect } = jest.requireActual<typeof import('react')>('react');
  return {
    router: { push: jest.fn(), replace: jest.fn(), back: jest.fn() },
    useLocalSearchParams: () => ({ slug: mockState.slug }),
    useFocusEffect: (effect: () => void) => useEffect(effect, [effect]),
  };
});
jest.mock('expo-image', () => ({ Image: () => null }));
jest.mock('expo-speech', () => ({ speak: jest.fn(), stop: jest.fn(() => Promise.resolve()) }));
jest.mock('expo-haptics', () => ({
  selectionAsync: jest.fn(),
  notificationAsync: jest.fn(),
  impactAsync: jest.fn(),
  NotificationFeedbackType: { Success: 'success' },
  ImpactFeedbackStyle: { Medium: 'medium' },
}));
jest.mock('expo-keep-awake', () => ({ useKeepAwake: jest.fn() }));
jest.mock('expo-sensors', () => ({
  Accelerometer: { setUpdateInterval: jest.fn(), addListener: () => ({ remove: jest.fn() }) },
}));
jest.mock('expo-media-library', () => ({ requestPermissionsAsync: jest.fn(), Asset: { create: jest.fn() } }));
jest.mock('expo-file-system', () => ({
  File: function File(uri: string) {
    return { delete: () => mockState.deleted.push(uri) };
  },
}));

/** MoveNet output for a person standing exactly in the target pose (3:4 frame). */
function perfectFrame(): FrameResult {
  const pose = guidedTarget(offlinePose('hands-on-hips')!).pose!;
  const output = pose.flatMap((j) => [j.y, (j.x * 144 + 24) / 192, 0.9]);
  return { output, width: 480, height: 640, mirrored: false, lumaCentre: 120, lumaEdge: 120, inferenceMs: 20 };
}

async function open() {
  return render(
    <SafeAreaProvider
      initialMetrics={{
        frame: { x: 0, y: 0, width: 390, height: 844 },
        insets: { top: 47, left: 0, right: 0, bottom: 34 },
      }}
    >
      <Provider store={makeStore()}>
        <GuidedScreen />
      </Provider>
    </SafeAreaProvider>,
  );
}

describe('guided camera', () => {
  let now = 1_000_000;
  beforeEach(() => {
    Object.assign(mockState, { hasPermission: true, canRequest: true, hasDevice: true, support: 'ready', slug: 'hands-on-hips' });
    mockState.deleted = [];
    jest.clearAllMocks();
    now = 1_000_000;
    jest.spyOn(Date, 'now').mockImplementation(() => now);
  });
  afterEach(() => jest.restoreAllMocks());

  const frames = async (count: number, stepMs = 200) => {
    for (let i = 0; i < count; i++) {
      now += stepMs;
      await act(async () => mockState.deliver!(perfectFrame()));
    }
  };

  it('asks for camera permission only on tap and explains on-device processing', async () => {
    mockState.hasPermission = false;
    await open();
    expect(screen.getByText(/never recorded or uploaded/)).toBeOnTheScreen();
    expect(mockState.request).not.toHaveBeenCalled();
    await fireEvent.press(screen.getByTestId('allow-camera'));
    expect(mockState.request).toHaveBeenCalledTimes(1);
  });

  it('offers Settings instead of a dead button when permission is blocked', async () => {
    Object.assign(mockState, { hasPermission: false, canRequest: false });
    await open();
    expect(screen.getByText('Open Settings')).toBeOnTheScreen();
    expect(screen.queryByTestId('allow-camera')).toBeNull();
  });

  it('guides to a hold, speaks, and does not capture by itself', async () => {
    await open();
    expect(screen.getByText(/Step into the frame/)).toBeOnTheScreen();
    await frames(8);
    expect(screen.getByText(/Great, hold it!/)).toBeOnTheScreen();
    expect(Speech.speak).toHaveBeenCalled();
    await frames(30);
    expect(mockState.capture).not.toHaveBeenCalled(); // auto-capture is opt-in
  });

  it('auto-capture fires once when switched on, then shows the review with the match', async () => {
    await open();
    await fireEvent.press(screen.getByLabelText('Auto'));
    await frames(25);
    expect(mockState.capture).toHaveBeenCalledTimes(1);
    expect(screen.getByText('Keep this photo?')).toBeOnTheScreen();
    expect(screen.getByText(/Pose match when taken: (9\d|100)%/)).toBeOnTheScreen();
    await fireEvent.press(screen.getByText('Retake'));
    expect(mockState.deleted).toEqual(['file:///tmp/p.jpg']); // temporary file removed
    expect(screen.getByTestId('shutter')).toBeOnTheScreen();
  });

  it('unsupported devices still get steps and a working shutter, without frame analysis', async () => {
    mockState.support = 'unsupported';
    await open();
    expect(screen.getByText(/isn't supported on this device/)).toBeOnTheScreen();
    expect(screen.getByText(/1\. Place both hands on your hips/)).toBeOnTheScreen();
    expect(mockState.camera.outputs).toEqual([expect.objectContaining({ kind: 'photo' })]);
    expect(screen.queryByLabelText('Auto')).toBeNull();
    await fireEvent.press(screen.getByTestId('shutter'));
    expect(mockState.capture).toHaveBeenCalledTimes(1);
    expect(screen.queryByText(/Pose match/)).toBeNull(); // no invented score
  });

  describe('camera problems', () => {
    beforeEach(() => {
      jest.useFakeTimers();
      jest.spyOn(console, 'warn').mockImplementation(() => undefined);
    });
    afterEach(() => jest.useRealTimers());
    const wait = (ms: number) => act(async () => jest.advanceTimersByTime(ms));
    const emit = (f: () => void) => act(async () => f());

    it('a harmless error while starting does not hide the camera', async () => {
      await open();
      await emit(() => mockState.camera.onError(new Error('Camera is not active.')));
      await emit(() => mockState.camera.onStarted());
      await wait(20_000);
      expect(screen.queryByText(/couldn't start/)).toBeNull();
      expect(mockState.camera.isActive).toBe(true);
    });

    it('never asks for torch before it is used, and only while running', async () => {
      await open();
      expect(mockState.camera.torchMode).toBeUndefined();
      await fireEvent.press(screen.getByLabelText('Light'));
      expect(mockState.camera.torchMode).toBeUndefined(); // not running yet
      await emit(() => mockState.camera.onStarted());
      expect(mockState.camera.torchMode).toBe('on');
      await fireEvent.press(screen.getByLabelText('Flip'));
      expect(mockState.camera).toMatchObject({ torchMode: undefined, mirrorMode: 'on' });
    });

    it('drops live guidance if the camera cannot start with it, then works', async () => {
      await open();
      expect(mockState.camera.outputs).toHaveLength(2);
      await emit(() => mockState.camera.onError(new Error('Failed to apply the stream configuration')));
      await wait(2_100);
      expect(mockState.camera.outputs).toHaveLength(1);
      await emit(() => mockState.camera.onStarted());
      await wait(20_000);
      expect(screen.queryByText(/couldn't start/)).toBeNull();
      expect(screen.getByText(/isn't supported on this device/)).toBeOnTheScreen();
    });

    it('a real failure shows the reason to testers and can be retried', async () => {
      mockState.support = 'unsupported';
      await open();
      await emit(() => mockState.camera.onError(new Error('Camera is disabled by policy')));
      await wait(2_100);
      expect(screen.getByText(/couldn't start/)).toBeOnTheScreen();
      expect(screen.getByText('Camera is disabled by policy')).toBeOnTheScreen();
      await fireEvent.press(screen.getByText('Try again'));
      await emit(() => mockState.camera.onStarted());
      expect(screen.queryByText(/couldn't start/)).toBeNull();
    });

    it('a camera that never starts, or does not exist, ends in a message instead of black', async () => {
      mockState.hasDevice = false;
      mockState.support = 'unsupported';
      await open();
      expect(screen.queryByText(/No camera was found/)).toBeNull(); // still looking
      await wait(8_100);
      expect(screen.getByText('No camera was found on this device.')).toBeOnTheScreen();
    });

    it('flipping starts over, so a front camera that never starts is reported', async () => {
      mockState.support = 'unsupported';
      await open();
      await emit(() => mockState.camera.onStarted());
      await fireEvent.press(screen.getByLabelText('Flip'));
      await wait(8_100);
      expect(screen.getByText(/couldn't start/)).toBeOnTheScreen();
    });

    it('an error while running does not shorten a later restart', async () => {
      mockState.support = 'unsupported';
      await open();
      await emit(() => mockState.camera.onStarted());
      await emit(() => mockState.camera.onError(new Error('The zoom animation was canceled')));
      await emit(() => mockState.camera.onStopped());
      await wait(5_000);
      expect(screen.queryByText(/couldn't start/)).toBeNull();
    });

    it('waits for another app to release the camera instead of failing', async () => {
      await open();
      await emit(() => mockState.camera.onInterruptionStarted());
      await wait(30_000);
      expect(screen.getByText(/resume automatically/)).toBeOnTheScreen();
      await emit(() => mockState.camera.onInterruptionEnded());
      await emit(() => mockState.camera.onStarted());
      expect(screen.queryByText(/resume automatically/)).toBeNull();
    });

    it('a failed photo keeps the camera and says so', async () => {
      await open();
      await emit(() => mockState.camera.onStarted());
      mockState.capture.mockImplementationOnce(() => Promise.reject(new Error('busy')));
      await fireEvent.press(screen.getByTestId('shutter'));
      expect(screen.getByText(/photo couldn't be taken/)).toBeOnTheScreen();
      expect(screen.queryByText(/couldn't start/)).toBeNull();
    });
  });

  it('two-person poses say live matching is not available', async () => {
    mockState.slug = 'pair-bench';
    await open();
    expect(screen.getByText(/works for one person/)).toBeOnTheScreen();
  });

  it('leaving with an unsaved photo deletes the temporary file', async () => {
    const view = await open();
    await fireEvent.press(screen.getByTestId('shutter'));
    expect(screen.getByText('Keep this photo?')).toBeOnTheScreen();
    await view.unmount();
    expect(mockState.deleted).toEqual(['file:///tmp/p.jpg']);
  });
});
