import { act, fireEvent, render, screen } from '@testing-library/react-native';
import * as Speech from 'expo-speech';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { Provider } from 'react-redux';

import GuidedScreen from '@/app/guided/[slug]';
import { guidedTarget, offlinePose } from '@/features/camera/offlinePoses';
import type { FrameResult } from '@/features/camera/usePoseFrames';
import '@/i18n';
import { makeStore } from '@/store';

const mockState = {
  hasPermission: true,
  canRequest: true,
  support: 'ready' as 'ready' | 'unsupported' | 'loading',
  slug: 'hands-on-hips',
  deliver: null as null | ((r: FrameResult) => void),
  request: jest.fn(),
  capture: jest.fn(() => Promise.resolve({ filePath: '/tmp/p.jpg', width: 3024, height: 4032 })),
  outputs: [] as unknown[],
  deleted: [] as string[],
};

jest.mock('react-native-vision-camera', () => ({
  Camera: (p: { outputs: unknown[] }) => {
    mockState.outputs = p.outputs;
    return null;
  },
  CommonResolutions: { UHD_4_3: { width: 3024, height: 4032 } },
  useCameraDevice: () => ({ id: 'back', hasTorch: true }),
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
    Object.assign(mockState, { hasPermission: true, canRequest: true, support: 'ready', slug: 'hands-on-hips' });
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
    expect(mockState.outputs).toEqual([expect.objectContaining({ kind: 'photo' })]);
    expect(screen.queryByLabelText('Auto')).toBeNull();
    await fireEvent.press(screen.getByTestId('shutter'));
    expect(mockState.capture).toHaveBeenCalledTimes(1);
    expect(screen.queryByText(/Pose match/)).toBeNull(); // no invented score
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
