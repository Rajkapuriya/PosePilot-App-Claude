import { uploadMedia, UploadError, type UploadDeps } from '@/features/media/uploadMedia';
import type { MediaInfo } from '@/services/api/types';

const media = (status: MediaInfo['status'], extra: Partial<MediaInfo> = {}): MediaInfo => ({
  id: 'm1',
  kind: 'reference',
  status,
  content_type: 'image/jpeg',
  width: null,
  height: null,
  byte_size: null,
  quality_hints: [],
  rejection_code: null,
  is_ai_generated: false,
  created_at: '2026-11-28T00:00:00Z',
  ...extra,
});

function deps(statuses: MediaInfo['status'][], storageOk = true) {
  const queue = [...statuses];
  const forms: FormData[] = [];
  const d: UploadDeps = {
    requestUploadUrl: jest.fn(async () => ({
      media_id: 'm1',
      upload_url: 'https://storage.test/bucket',
      fields: { key: 'users/u/reference/m1', 'Content-Type': 'image/jpeg', policy: 'p' },
      expires_in: 300,
      max_bytes: 1000,
    })),
    confirmUpload: jest.fn(async () => media(queue.shift() ?? 'processing')),
    getMedia: jest.fn(async () => media(queue.shift() ?? 'processing')),
    postToStorage: jest.fn(async (_url: string, form: FormData) => {
      forms.push(form);
      return { ok: storageOk, status: storageOk ? 204 : 403 };
    }),
    sleep: jest.fn(async () => undefined),
  };
  return { d, forms };
}

const image = {
  uri: 'file:///tmp/a.jpg',
  contentType: 'image/jpeg' as const,
  byteSize: 900,
  part: new Blob(['x'], { type: 'image/jpeg' }),
};

describe('uploadMedia', () => {
  it('uploads, confirms and polls until ready', async () => {
    const { d, forms } = deps(['processing', 'processing', 'ready']);
    const result = await uploadMedia(d, 'reference', image);
    expect(result.status).toBe('ready');
    expect(d.requestUploadUrl).toHaveBeenCalledWith({ kind: 'reference', content_type: 'image/jpeg', byte_size: 900 });
    expect(d.getMedia).toHaveBeenCalledTimes(2);
    // S3 POST policy requires every policy field before the file, and the file last.
    const names = Array.from((forms[0] as unknown as { keys(): Iterable<string> }).keys());
    expect(names).toEqual(['key', 'Content-Type', 'policy', 'file']);
  });

  it('surfaces server-side rejection with its code', async () => {
    const { d } = deps(['processing']);
    (d.getMedia as jest.Mock).mockResolvedValueOnce(media('rejected', { rejection_code: 'too_small' }));
    await expect(uploadMedia(d, 'reference', image)).rejects.toMatchObject({
      code: 'rejected',
      media: { rejection_code: 'too_small' },
    });
  });

  it('fails fast when storage refuses the upload and never confirms', async () => {
    const { d } = deps([], false);
    await expect(uploadMedia(d, 'destination', image)).rejects.toBeInstanceOf(UploadError);
    expect(d.confirmUpload).not.toHaveBeenCalled();
  });

  it('times out after bounded polling', async () => {
    const { d } = deps([]);
    await expect(uploadMedia(d, 'capture', image)).rejects.toMatchObject({ code: 'timeout' });
    expect((d.getMedia as jest.Mock).mock.calls.length).toBeLessThanOrEqual(10);
  });
});
