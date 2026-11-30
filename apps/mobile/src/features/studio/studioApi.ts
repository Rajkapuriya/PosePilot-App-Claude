/**
 * Phase 2 endpoints: reference profiles, destinations, pose library, photoshoots,
 * generation jobs, poses, captures and credits. Responses carry short-lived signed
 * image URLs, so image-bearing queries are not cached for long.
 */
import { baseApi } from '@/services/api/baseApi';
import type {
  Capture,
  CaptureIn,
  CreditBalance,
  Destination,
  GeneratedPose,
  GenerationJob,
  Page,
  Photoshoot,
  PhotoshootIn,
  PoseDetail,
  PoseTemplate,
  PoseTemplateDetail,
  ReferenceProfile,
  ReferenceProfileIn,
  Style,
} from '@/services/api/types';

const SIGNED_URL_CACHE_S = 240; // well inside the 10-minute signed URL lifetime

export interface TemplateFilters {
  posture?: 'standing' | 'seated' | 'leaning' | 'walking';
  participants?: 1 | 2;
  max_difficulty?: 'easy' | 'medium' | 'hard';
  accessibility?: string[];
  q?: string;
  favorites?: boolean;
}

export function templateQuery(f: TemplateFilters): string {
  const params = new URLSearchParams();
  if (f.posture) params.set('posture', f.posture);
  if (f.participants) params.set('participants', String(f.participants));
  if (f.max_difficulty) params.set('max_difficulty', f.max_difficulty);
  for (const tag of f.accessibility ?? []) params.append('accessibility', tag);
  if (f.q?.trim()) params.set('q', f.q.trim());
  if (f.favorites) params.set('favorites', 'true');
  const qs = params.toString();
  return qs ? `/pose-templates?${qs}` : '/pose-templates';
}

const id = encodeURIComponent;

export const studioApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    // ---- platform config (what the server's AI setup means for privacy notices)
    appConfig: build.query<{ ai_provider_is_mock: boolean; scene_ai_trains_on_inputs: boolean }, void>({
      query: () => '/config/app',
    }),

    // ---- credits
    credits: build.query<CreditBalance, void>({
      query: () => '/billing/credits',
      providesTags: ['Credits'],
    }),

    // ---- reference profiles
    referenceProfiles: build.query<ReferenceProfile[], void>({
      query: () => '/reference-profiles',
      providesTags: ['References'],
      keepUnusedDataFor: SIGNED_URL_CACHE_S,
    }),
    createReferenceProfile: build.mutation<ReferenceProfile, ReferenceProfileIn>({
      query: (body) => ({ url: '/reference-profiles', method: 'POST', body }),
      invalidatesTags: ['References'],
    }),
    addReferenceImage: build.mutation<ReferenceProfile, { profileId: string; mediaId: string; role: 'selfie' | 'full_body' | 'other' }>({
      query: ({ profileId, mediaId, role }) => ({
        url: `/reference-profiles/${id(profileId)}/images`,
        method: 'POST',
        body: { media_id: mediaId, role },
      }),
      invalidatesTags: ['References'],
    }),
    removeReferenceImage: build.mutation<void, { profileId: string; imageId: string }>({
      query: ({ profileId, imageId }) => ({
        url: `/reference-profiles/${id(profileId)}/images/${id(imageId)}`,
        method: 'DELETE',
      }),
      invalidatesTags: ['References'],
    }),
    deleteReferenceProfile: build.mutation<void, string>({
      query: (profileId) => ({ url: `/reference-profiles/${id(profileId)}`, method: 'DELETE' }),
      invalidatesTags: ['References'],
    }),

    // ---- destinations
    destinations: build.query<Page<Destination>, void>({
      query: () => '/destinations?limit=20',
      providesTags: ['Destinations'],
      keepUnusedDataFor: SIGNED_URL_CACHE_S,
    }),
    destination: build.query<Destination, string>({
      query: (destId) => `/destinations/${id(destId)}`,
      providesTags: (_r, _e, destId) => [{ type: 'Destinations', id: destId }],
      keepUnusedDataFor: SIGNED_URL_CACHE_S,
    }),
    createDestination: build.mutation<Destination, { mediaId: string; name?: string }>({
      query: ({ mediaId, name }) => ({ url: '/destinations', method: 'POST', body: { media_id: mediaId, name } }),
      invalidatesTags: ['Destinations'],
    }),
    analyzeDestination: build.mutation<Destination, string>({
      query: (destId) => ({ url: `/destinations/${id(destId)}/analyze`, method: 'POST' }),
      invalidatesTags: (_r, _e, destId) => ['Destinations', { type: 'Destinations', id: destId }],
    }),
    deleteDestination: build.mutation<void, string>({
      query: (destId) => ({ url: `/destinations/${id(destId)}`, method: 'DELETE' }),
      invalidatesTags: ['Destinations'],
    }),

    // ---- pose library
    styles: build.query<Style[], void>({ query: () => '/styles' }),
    templates: build.query<PoseTemplate[], TemplateFilters>({
      query: templateQuery,
      providesTags: ['Templates'],
    }),
    template: build.query<PoseTemplateDetail, string>({
      query: (templateId) => `/pose-templates/${id(templateId)}`,
      providesTags: (_r, _e, templateId) => [{ type: 'Templates', id: templateId }],
    }),
    setTemplateFavorite: build.mutation<void, { templateId: string; on: boolean }>({
      query: ({ templateId, on }) => ({
        url: `/pose-templates/${id(templateId)}/favorite`,
        method: on ? 'POST' : 'DELETE',
      }),
      invalidatesTags: ['Templates'],
    }),

    // ---- photoshoots & generation
    photoshoots: build.query<Page<Photoshoot>, void>({
      query: () => '/photoshoots?limit=20',
      providesTags: ['Photoshoots'],
      keepUnusedDataFor: SIGNED_URL_CACHE_S,
    }),
    createPhotoshoot: build.mutation<Photoshoot, PhotoshootIn>({
      query: (body) => ({ url: '/photoshoots', method: 'POST', body }),
      invalidatesTags: ['Photoshoots'],
    }),
    deletePhotoshoot: build.mutation<void, string>({
      query: (sessionId) => ({ url: `/photoshoots/${id(sessionId)}`, method: 'DELETE' }),
      invalidatesTags: ['Photoshoots', 'Poses'],
    }),
    generate: build.mutation<GenerationJob, { sessionId: string; idempotencyKey: string }>({
      query: ({ sessionId, idempotencyKey }) => ({
        url: `/photoshoots/${id(sessionId)}/generate`,
        method: 'POST',
        headers: { 'Idempotency-Key': idempotencyKey },
      }),
      invalidatesTags: ['Photoshoots', 'Credits'],
    }),
    job: build.query<GenerationJob, string>({
      query: (jobId) => `/generation-jobs/${id(jobId)}`,
      providesTags: (_r, _e, jobId) => [{ type: 'Job', id: jobId }],
      keepUnusedDataFor: 0,
    }),
    cancelJob: build.mutation<GenerationJob, string>({
      query: (jobId) => ({ url: `/generation-jobs/${id(jobId)}/cancel`, method: 'POST' }),
      invalidatesTags: (_r, _e, jobId) => [{ type: 'Job', id: jobId }, 'Credits', 'Photoshoots'],
    }),

    // ---- poses
    gallery: build.query<Page<GeneratedPose>, { favorites?: boolean }>({
      query: ({ favorites }) => (favorites ? '/poses?favorites=true&limit=50' : '/poses?limit=50'),
      providesTags: ['Poses'],
      keepUnusedDataFor: SIGNED_URL_CACHE_S,
    }),
    pose: build.query<PoseDetail, string>({
      query: (poseId) => `/poses/${id(poseId)}`,
      providesTags: (_r, _e, poseId) => [{ type: 'Poses', id: poseId }],
      keepUnusedDataFor: SIGNED_URL_CACHE_S,
    }),
    setPoseFavorite: build.mutation<void, { poseId: string; on: boolean }>({
      query: ({ poseId, on }) => ({ url: `/poses/${id(poseId)}/favorite`, method: on ? 'POST' : 'DELETE' }),
      invalidatesTags: (_r, _e, { poseId }) => ['Poses', { type: 'Poses', id: poseId }],
    }),
    regeneratePose: build.mutation<GenerationJob, { poseId: string; idempotencyKey: string }>({
      query: ({ poseId, idempotencyKey }) => ({
        url: `/poses/${id(poseId)}/regenerate`,
        method: 'POST',
        headers: { 'Idempotency-Key': idempotencyKey },
      }),
      invalidatesTags: ['Credits', 'Photoshoots'],
    }),

    // ---- captures
    captures: build.query<Page<Capture>, void>({
      query: () => '/captures?limit=50',
      providesTags: ['Captures'],
      keepUnusedDataFor: SIGNED_URL_CACHE_S,
    }),
    capture: build.query<Capture, string>({
      query: (captureId) => `/captures/${id(captureId)}`,
      providesTags: (_r, _e, captureId) => [{ type: 'Captures', id: captureId }],
      keepUnusedDataFor: SIGNED_URL_CACHE_S,
    }),
    createCapture: build.mutation<Capture, CaptureIn>({
      query: (body) => ({ url: '/captures', method: 'POST', body }),
      invalidatesTags: ['Captures'],
    }),
    captureFeedback: build.mutation<Capture, { captureId: string; rating?: number; success?: boolean }>({
      query: ({ captureId, ...body }) => ({ url: `/captures/${id(captureId)}/feedback`, method: 'POST', body }),
      invalidatesTags: (_r, _e, { captureId }) => [{ type: 'Captures', id: captureId }],
    }),
    deleteCapture: build.mutation<void, string>({
      query: (captureId) => ({ url: `/captures/${id(captureId)}`, method: 'DELETE' }),
      invalidatesTags: ['Captures'],
    }),
  }),
});

export const {
  useAppConfigQuery,
  useCreditsQuery,
  useReferenceProfilesQuery,
  useCreateReferenceProfileMutation,
  useAddReferenceImageMutation,
  useRemoveReferenceImageMutation,
  useDeleteReferenceProfileMutation,
  useDestinationsQuery,
  useDestinationQuery,
  useCreateDestinationMutation,
  useAnalyzeDestinationMutation,
  useDeleteDestinationMutation,
  useStylesQuery,
  useTemplatesQuery,
  useTemplateQuery,
  useSetTemplateFavoriteMutation,
  usePhotoshootsQuery,
  useCreatePhotoshootMutation,
  useDeletePhotoshootMutation,
  useGenerateMutation,
  useJobQuery,
  useCancelJobMutation,
  useGalleryQuery,
  usePoseQuery,
  useSetPoseFavoriteMutation,
  useRegeneratePoseMutation,
  useCapturesQuery,
  useCaptureQuery,
  useCreateCaptureMutation,
  useCaptureFeedbackMutation,
  useDeleteCaptureMutation,
} = studioApi;
