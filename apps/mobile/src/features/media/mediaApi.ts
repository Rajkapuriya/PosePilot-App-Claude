import { File } from 'expo-file-system';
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
export async function prepareImage(uri: string): Promise<PreparedImage> {
  // Render first: sizes reported by cameras/pickers may be pre-rotation, which would distort a resize.
  let rendered = await ImageManipulator.ImageManipulator.manipulate(uri).renderAsync();
  const { width, height } = rendered;
  if (Math.max(width, height) > MAX_EDGE) {
    const target = width >= height ? { width: MAX_EDGE } : { height: MAX_EDGE };
    rendered = await ImageManipulator.ImageManipulator.manipulate(rendered).resize(target).renderAsync();
  }
  const saved = await rendered.saveAsync({ compress: 0.88, format: ImageManipulator.SaveFormat.JPEG });
  const file = new File(saved.uri);
  return { uri: saved.uri, contentType: 'image/jpeg', byteSize: file.size, part: file };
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
