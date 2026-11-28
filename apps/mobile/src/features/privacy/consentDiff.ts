import type { ConsentChange, ConsentState } from '@/services/api/types';

/** Build the change set: only purposes whose choice differs from server state, or that need re-consent. */
export function diffConsents(states: ConsentState[], choices: Record<string, boolean>): ConsentChange[] {
  return states
    .filter((s) => {
      const chosen = choices[s.purpose] ?? false;
      const effective = s.granted && !s.reconsent_required;
      return chosen !== effective;
    })
    .map((s) => ({
      purpose: s.purpose,
      granted: choices[s.purpose] ?? false,
      document_version_id: choices[s.purpose] ? (s.current_document?.id ?? null) : null,
    }));
}
