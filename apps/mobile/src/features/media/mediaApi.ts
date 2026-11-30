import * as ImageManipulator from 'expo-image-manipulator';

import { baseApi } from '@/services/api/baseApi';
import type { MediaInfo, UploadUrl, UploadUrlRequest } from '@/services/api/types';
import type { AppDispatch } from '@/store';

import { uploadMedia, type PreparedImage } from './uploadMedia';

export const mediaApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    uploadUrl: build.mutation<UploadUrl, UploadUrlRequest>({
      query: (body) => ({ url: '/media/upload-url', method: 'POST', body }),
    }),
    confirmUpload: build.mutation<MediaInfo, string>({
      query: (media_id) => ({ url: '/media/confirm-upload', method: 'POST', body: { media_id } }),
    }),
    media: build.query<MediaInfo, string>({
      query: (id) => `/media/${encodeURIComponent(id)}`,
      providesTags: (_r, _e, id) => [{ type: 'Media', id }],
      keepUnusedDataFor: 0, // signed URLs expire; always refetch
    }),
    deleteMedia: build.mutation<void, string>({
      query: (id) => ({ url: `/media/${encodeURIComponent(id)}`, method: 'DELETE' }),
      invalidatesTags: (_r, _e, id) => [{ type: 'Media', id }],
    }),
  }),
});

export const { useMediaQuery, useDeleteMediaMutation } = mediaApi;

const MAX_EDGE = 2048;

/** Downscale + re-encode as JPEG (strips EXIF/GPS on device). */
export async function prepareImage(uri: string, width: number, height: number): Promise<PreparedImage> {
  const scale = Math.min(1, MAX_EDGE / Math.max(width, height));
  const context = ImageManipulator.ImageManipulator.manipulate(uri);
  if (scale < 1) context.resize({ width: Math.round(width * scale), height: Math.round(height * scale) });
  const rendered = await context.renderAsync();
  const saved = await rendered.saveAsync({ compress: 0.88, format: ImageManipulator.SaveFormat.JPEG });
  const size = (await fetch(saved.uri).then((r) => r.blob())).size;
  return { uri: saved.uri, contentType: 'image/jpeg', byteSize: size };
}

export function uploadWithStore(dispatch: AppDispatch, kind: UploadUrlRequest['kind'], image: PreparedImage) {
  return uploadMedia(
    {
      requestUploadUrl: (body) => dispatch(mediaApi.endpoints.uploadUrl.initiate(body)).unwrap(),
      confirmUpload: (id) => dispatch(mediaApi.endpoints.confirmUpload.initiate(id)).unwrap(),
      getMedia: (id) =>
        dispatch(mediaApi.endpoints.media.initiate(id, { forceRefetch: true, subscribe: false })).unwrap(),
      postToStorage: async (url, form) => {
        const res = await fetch(url, { method: 'POST', body: form });
        return { ok: res.ok, status: res.status };
      },
      sleep: (ms) => new Promise((resolve) => setTimeout(resolve, ms)),
    },
    kind,
    image,
  );
}
