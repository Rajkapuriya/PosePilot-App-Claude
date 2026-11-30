import { authReducer, sessionStarted, signedOut, userUpdated } from '@/features/auth/authSlice';
import { diffConsents } from '@/features/privacy/consentDiff';
import { NETWORK_ERROR, problemFromError, toProblem } from '@/services/api/problem';
import type { ConsentState, User } from '@/services/api/types';
import { loginSchema, newPasswordSchema, registerSchema } from '@/validation/auth';

import en from '@/i18n/locales/en.json';
import gu from '@/i18n/locales/gu.json';
import hi from '@/i18n/locales/hi.json';

describe('validation (mirrors backend rules)', () => {
  it.each([
    ['correct-horse-42', true],
    ['short1!', false],
    ['onlyletterslong', false],
    ['1234567890', false],
    [' leading-space-1', false],
    ['पासवर्ड-सुरक्षित-1', true],
  ])('password %p valid=%p', (pw, ok) => {
    expect(newPasswordSchema.safeParse(pw).success).toBe(ok);
  });

  it('requires 18+ confirmation and a valid email', () => {
    const bad = registerSchema.safeParse({ email: 'nope', password: 'correct-horse-42', confirmOver18: false });
    expect(bad.success).toBe(false);
    const messages = bad.error!.issues.map((i) => i.message);
    expect(messages).toEqual(expect.arrayContaining(['validation.emailInvalid', 'validation.over18Required']));
    expect(
      registerSchema.safeParse({ email: 'a@b.co', password: 'correct-horse-42', confirmOver18: true }).success,
    ).toBe(true);
  });

  it('login only requires a non-empty password', () => {
    expect(loginSchema.safeParse({ email: 'a@b.co', password: 'x' }).success).toBe(true);
    expect(loginSchema.safeParse({ email: 'a@b.co', password: '' }).success).toBe(false);
  });
});

describe('auth slice', () => {
  const user = { id: 'u1', email: 'a@b.co' } as User;
  it('keeps the access token in memory and clears everything on sign-out', () => {
    let state = authReducer(undefined, { type: '@@init' });
    expect(state.status).toBe('bootstrapping');
    state = authReducer(state, sessionStarted({ accessToken: 'tok', user }));
    expect(state).toMatchObject({ status: 'signedIn', accessToken: 'tok' });
    state = authReducer(state, userUpdated({ ...user, locale: 'gu' }));
    expect(state.user?.locale).toBe('gu');
    state = authReducer(state, signedOut());
    expect(state).toEqual({ status: 'signedOut', accessToken: null, user: null });
  });
});

describe('problem parsing', () => {
  it('reads problem+json bodies', () => {
    expect(toProblem(409, { code: 'EMAIL_TAKEN', title: 'Taken', request_id: 'r' })).toMatchObject({
      status: 409,
      code: 'EMAIL_TAKEN',
      requestId: 'r',
    });
  });
  it('maps fetch failures to a network error', () => {
    expect(problemFromError({ status: 'FETCH_ERROR', error: 'x' }).code).toBe(NETWORK_ERROR);
    expect(problemFromError(new Error('boom')).code).toBe('UNKNOWN');
  });
});

describe('consent diff', () => {
  const doc = {
    id: 'doc-2',
    doc_type: 'terms',
    locale: 'en',
    version: '2',
    title: 'T',
    url: 'u',
    effective_at: '',
    is_draft: true,
  };
  const state = (purpose: string, granted: boolean, reconsent = false, withDoc = true): ConsentState =>
    ({
      purpose,
      granted,
      required: false,
      accepted_version_id: null,
      current_document: withDoc ? doc : null,
      reconsent_required: reconsent,
      updated_at: null,
    }) as ConsentState;

  it('only sends changed purposes, with the current document version when granting', () => {
    const changes = diffConsents(
      [state('terms_of_service', true), state('analytics', false, false, false), state('marketing', true, false, false)],
      { terms_of_service: true, analytics: true, marketing: false },
    );
    expect(changes).toEqual([
      { purpose: 'analytics', granted: true, document_version_id: null },
      { purpose: 'marketing', granted: false, document_version_id: null },
    ]);
  });

  it('re-sends acceptance when the document changed materially', () => {
    expect(diffConsents([state('terms_of_service', true, true)], { terms_of_service: true })).toEqual([
      { purpose: 'terms_of_service', granted: true, document_version_id: 'doc-2' },
    ]);
  });
});

describe('translations', () => {
  type Tree = { [key: string]: string | Tree };
  const flat = (obj: Tree, out: Record<string, string> = {}, p = ''): Record<string, string> => {
    for (const [k, v] of Object.entries(obj)) {
      if (k === '_meta') continue;
      if (typeof v === 'object') flat(v, out, `${p}${k}.`);
      else out[`${p}${k}`] = v;
    }
    return out;
  };
  const base = flat(en as Tree);
  const placeholders = (s: string) => (s.match(/\{\{\w+\}\}/g) ?? []).sort();

  it.each([
    ['hi', hi],
    ['gu', gu],
  ])('%s has exactly the English keys and placeholders', (_name, locale) => {
    const l = flat(locale as Tree);
    expect(Object.keys(l).sort()).toEqual(Object.keys(base).sort());
    for (const key of Object.keys(base)) {
      expect([key, placeholders(l[key]!)]).toEqual([key, placeholders(base[key]!)]);
    }
  });
});
