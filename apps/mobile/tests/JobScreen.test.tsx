import { render, screen } from '@testing-library/react-native';
import { Provider } from 'react-redux';

import JobScreen from '@/app/jobs/[id]';
import '@/i18n';
import { baseApi } from '@/services/api/baseApi';
import { makeStore } from '@/store';

jest.mock('expo-router', () => ({
  router: { push: jest.fn(), replace: jest.fn() },
  useLocalSearchParams: () => ({ id: 'job-1' }),
}));
jest.mock('expo-image', () => ({ Image: () => null }));

const pose = (position: number, status: string, extra: object = {}) => ({
  id: `pose-${position}`,
  job_id: 'job-1',
  position,
  status,
  error_code: status === 'failed' ? 'provider_error' : null,
  template_id: `t${position}`,
  title: `Pose title ${position}`,
  preview: null,
  is_ai_generated: true,
  is_mock: true,
  provider: 'mock',
  is_favorite: false,
  delivered_at: null,
  ...extra,
});

describe('JobScreen', () => {
  afterEach(() => jest.restoreAllMocks());

  it('reports a partial result honestly: refund count, mock notice, failed tiles not tappable', async () => {
    const fetchSpy = jest.spyOn(global, 'fetch').mockResolvedValue(
      new Response(
        JSON.stringify({
          id: 'job-1',
          session_id: 's1',
          status: 'completed',
          stage: 'done',
          requested_count: 2,
          delivered_count: 1,
          failed_count: 1,
          created_at: '2026-11-29T00:00:00Z',
          updated_at: '2026-11-29T00:00:00Z',
          error_code: null,
          provider: 'mock',
          is_mock: true,
          cancel_requested: false,
          credits: { reserved: 2, settled: 1, refunded: 1 },
          poses: [
            pose(0, 'delivered', { preview: { media_id: 'm0', status: 'ready', url: 'https://x.invalid/a' } }),
            pose(1, 'failed'),
          ],
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    );
    const store = makeStore();
    const view = await render(
      <Provider store={store}>
        <JobScreen />
      </Provider>,
    );
    expect(await screen.findByText("Some previews couldn't be created. Credits refunded: 1.")).toBeOnTheScreen();
    expect(screen.getByText(/Development mode: previews are mock images/)).toBeOnTheScreen();
    expect(screen.getByText('MOCK')).toBeOnTheScreen();
    expect(screen.getByLabelText('Pose title 1: Failed — refunded')).toBeDisabled();
    expect(screen.getByLabelText('Pose title 0: Ready')).toBeEnabled();
    expect(screen.queryByText('Cancel generation')).toBeNull(); // finished jobs can't be cancelled
    const url = String(fetchSpy.mock.calls[0]?.[0] instanceof Request ? fetchSpy.mock.calls[0][0].url : '');
    expect(url).toContain('/generation-jobs/job-1');
    await view.unmount();
    store.dispatch(baseApi.util.resetApiState());
  });
});
