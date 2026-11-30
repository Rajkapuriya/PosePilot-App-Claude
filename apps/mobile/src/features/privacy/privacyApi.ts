import { baseApi } from '@/services/api/baseApi';
import type { ConsentChange, ConsentSummary, User, UserPatch } from '@/services/api/types';

export const privacyApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    consents: build.query<ConsentSummary, void>({
      query: () => '/users/me/consents',
      providesTags: ['Consents'],
    }),
    updateConsents: build.mutation<ConsentSummary, ConsentChange[]>({
      query: (changes) => ({ url: '/users/me/consents', method: 'POST', body: { changes } }),
      // Write the authoritative server state straight into the cache.
      async onQueryStarted(_changes, { dispatch, queryFulfilled }) {
        const { data } = await queryFulfilled;
        dispatch(privacyApi.util.upsertQueryData('consents', undefined, data));
      },
    }),
    attestAge: build.mutation<User, void>({
      query: () => ({ url: '/users/me/age-attestation', method: 'POST', body: { confirm_over_18: true } }),
      invalidatesTags: ['Me'],
    }),
    updateMe: build.mutation<User, UserPatch>({
      query: (body) => ({ url: '/users/me', method: 'PATCH', body }),
      invalidatesTags: ['Me'],
    }),
    deleteAccount: build.mutation<{ message: string }, { password?: string }>({
      query: ({ password }) => ({
        url: '/users/me',
        method: 'DELETE',
        body: { password: password || null, confirm: 'DELETE' },
      }),
    }),
  }),
});

export const {
  useConsentsQuery,
  useUpdateConsentsMutation,
  useAttestAgeMutation,
  useUpdateMeMutation,
  useDeleteAccountMutation,
} = privacyApi;
