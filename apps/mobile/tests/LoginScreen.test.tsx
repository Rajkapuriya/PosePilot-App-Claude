import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import { Provider } from 'react-redux';

import LoginScreen from '@/app/login';
import '@/i18n';
import { makeStore } from '@/store';

jest.mock('expo-router', () => ({ router: { push: jest.fn(), replace: jest.fn() } }));

async function renderLogin() {
  const store = makeStore();
  await render(
    <Provider store={store}>
      <LoginScreen />
    </Provider>,
  );
  return store;
}

describe('LoginScreen', () => {
  afterEach(() => {
    jest.restoreAllMocks();
  });

  it('shows accessible validation errors without calling the API', async () => {
    const fetchSpy = jest.spyOn(global, 'fetch');
    await renderLogin();
    await fireEvent.press(screen.getByTestId('login-submit'));
    expect(await screen.findByText('⚠ Enter a valid email address.')).toBeOnTheScreen();
    expect(screen.getByText('⚠ This field is required.')).toBeOnTheScreen();
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it('shows a localised message for invalid credentials and stays signed out', async () => {
    jest.spyOn(global, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ code: 'INVALID_CREDENTIALS', title: 'x', status: 401 }), {
        status: 401,
        headers: { 'Content-Type': 'application/problem+json' },
      }),
    );
    const store = await renderLogin();
    await fireEvent.changeText(screen.getByTestId('login-email'), 'ana@example.com');
    await fireEvent.changeText(screen.getByTestId('login-password'), 'wrong-password-1');
    await fireEvent.press(screen.getByTestId('login-submit'));
    await waitFor(() => expect(screen.getByText('Email or password is incorrect.')).toBeOnTheScreen());
    expect(store.getState().auth.status).not.toBe('signedIn');
  });
});
