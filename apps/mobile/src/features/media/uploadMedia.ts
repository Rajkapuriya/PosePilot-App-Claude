/**
 * Secure upload: request presigned POST -> upload directly to private storage ->
 * confirm -> poll until the server has validated and sanitised the image.
 * Images are downscaled and re-encoded on device first, which also drops EXIF/GPS
 * before anything leaves the phone (the server strips metadata again regardless).
 */
import type { MediaInfo, UploadUrl, UploadUrlRequest } from '@/services/api/types';

export interface PreparedImage {
  uri: string;
  contentType: 'image/jpeg';
  byteSize: number;
}

export interface UploadDeps {
  requestUploadUrl(body: UploadUrlRequest): Promise<UploadUrl>;
  confirmUpload(mediaId: string): Promise<MediaInfo>;
  getMedia(mediaId: string): Promise<MediaInfo>;
  postToStorage(url: string, form: FormData): Promise<{ ok: boolean; status: number }>;
  sleep(ms: number): Promise<void>;
}

export class UploadError extends Error {
  constructor(
    readonly code: 'storage_rejected' | 'rejected' | 'timeout',
    readonly media?: MediaInfo,
  ) {
    super(code);
  }
}

const POLL_DELAYS_MS = [500, 1000, 1500, 2000, 3000, 4000, 5000, 5000, 5000, 5000];

export async function uploadMedia(
  deps: UploadDeps,
  kind: UploadUrlRequest['kind'],
  image: PreparedImage,
): Promise<MediaInfo> {
  const presigned = await deps.requestUploadUrl({
    kind,
    content_type: image.contentType,
    byte_size: image.byteSize,
  });

  const form = new FormData();
  for (const [key, value] of Object.entries(presigned.fields)) form.append(key, value);
  // The file must be the last field for S3 POST policies.
  form.append('file', { uri: image.uri, name: 'upload.jpg', type: image.contentType } as unknown as Blob);
  const stored = await deps.postToStorage(presigned.upload_url, form);
  if (!stored.ok) throw new UploadError('storage_rejected');

  let media = await deps.confirmUpload(presigned.media_id);
  for (const delay of POLL_DELAYS_MS) {
    if (media.status === 'ready') return media;
    if (media.status === 'rejected') throw new UploadError('rejected', media);
    await deps.sleep(delay);
    media = await deps.getMedia(presigned.media_id);
  }
  if (media.status === 'ready') return media;
  throw new UploadError(media.status === 'rejected' ? 'rejected' : 'timeout', media);
}
