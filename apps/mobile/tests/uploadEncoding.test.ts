/**
 * Runs uploads through the encoder the app really uses. Expo replaces global `fetch`, and its
 * multipart encoder rejects React Native's `{ uri, name, type }` file parts, so a faked network
 * step cannot catch a wrong file format.
 */
import { convertFormDataAsync } from 'expo/src/winter/fetch/convertFormData';

import { uploadMedia, type PreparedImage } from '@/features/media/uploadMedia';
import { problemFromError } from '@/services/api/problem';
import type { MediaInfo } from '@/services/api/types';

// jest-expo mocks this module; the app does not.
const { installFormDataPatch } = jest.requireActual<typeof import('expo/src/winter/FormData')>('expo/src/winter/FormData');
const { default: RNFormData } = jest.requireActual<{ default: typeof FormData }>(
  'react-native/Libraries/Network/FormData',
);

const JPEG = new Uint8Array([0xff, 0xd8, 0xff, 0xe0, 1, 2, 3]);
const ready = { id: 'm1', status: 'ready' } as MediaInfo;

// Same surface as expo-file-system's File: not a Blob subclass, but has name, type and bytes().
const image: PreparedImage = {
  uri: 'file:///cache/a.jpg',
  contentType: 'image/jpeg',
  byteSize: JPEG.length,
  part: { name: 'a.jpg', type: 'image/jpeg', bytes: async () => JPEG } as unknown as Blob,
};

function deps(post: (form: FormData) => Promise<void>) {
  return {
    requestUploadUrl: async () => ({
      media_id: 'm1',
      upload_url: 'http://pc.test/dev-storage/upload',
      fields: { key: 'users/u/reference/m1', 'Content-Type': 'image/jpeg', signature: 's' },
      expires_in: 300,
      max_bytes: 1000,
    }),
    confirmUpload: jest.fn(async () => ready),
    getMedia: async () => ready,
    postToStorage: async (_url: string, form: FormData) => {
      await post(form);
      return { ok: true, status: 204 };
    },
    sleep: async () => undefined,
  };
}

describe('upload encoding', () => {
  const original = global.FormData;
  beforeAll(() => {
    global.FormData = installFormDataPatch(RNFormData) as unknown as typeof FormData;
  });
  afterAll(() => {
    global.FormData = original;
  });

  it('produces a multipart body with the policy fields first and the JPEG last', async () => {
    let body = new Uint8Array();
    const d = deps(async (form) => {
      body = new Uint8Array((await convertFormDataAsync(form)).body);
    });
    await expect(uploadMedia(d, 'reference', image)).resolves.toBe(ready);

    const text = Buffer.from(body).toString('latin1');
    const names = [...text.matchAll(/form-data; name="([^"]+)"/g)].map((m) => m[1]);
    expect(names).toEqual(['key', 'Content-Type', 'signature', 'file']);
    expect(text).toContain('filename="a.jpg"');
    expect(text).toContain(Buffer.from(JPEG).toString('latin1'));
  });

  it('a failed transfer gives a specific message instead of a generic one', async () => {
    const d = deps(async () => {
      throw new Error('socket closed');
    });
    const error: unknown = await uploadMedia(d, 'reference', image).catch((e: unknown) => e);
    expect(problemFromError(error).code).toBe('UPLOAD_FAILED');
    expect(d.confirmUpload).not.toHaveBeenCalled();
  });
});
