import { useConsentsQuery } from '@/features/privacy/privacyApi';
import { useAppSelector } from '@/store';

export interface AppGate {
  /** False while restoring the session or loading consent state (keep splash up). */
  ready: boolean;
  signedOut: boolean;
  needsAge: boolean;
  needsConsent: boolean;
  member: boolean;
}

/**
 * Derives navigation guards from server-authoritative state. These guards only shape the
 * UI; the backend enforces the same rules on every request.
 */
export function useAppGate(): AppGate {
  const { status, user } = useAppSelector((s) => s.auth);
  const signedIn = status === 'signedIn';
  const consents = useConsentsQuery(undefined, { skip: !signedIn || !user?.age_attested });

  if (status === 'bootstrapping') {
    return { ready: false, signedOut: false, needsAge: false, needsConsent: false, member: false };
  }
  if (!signedIn || !user) {
    return { ready: true, signedOut: true, needsAge: false, needsConsent: false, member: false };
  }
  if (!user.age_attested) {
    return { ready: true, signedOut: false, needsAge: true, needsConsent: false, member: false };
  }
  if (consents.isLoading) {
    return { ready: false, signedOut: false, needsAge: false, needsConsent: false, member: false };
  }
  // If consent state cannot be loaded, show the consent screen (which has its own retry).
  const accountReady = consents.data?.account_ready === true;
  return {
    ready: true,
    signedOut: false,
    needsAge: false,
    needsConsent: !accountReady,
    member: accountReady,
  };
}
