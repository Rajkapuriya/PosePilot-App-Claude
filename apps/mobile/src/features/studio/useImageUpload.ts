/**
 * Pick (library) or take (camera) a photo, downscale/re-encode it on device (drops EXIF/GPS),
 * upload it via a presigned POST and wait for server validation.
 * Camera permission is requested only when the user taps "Take photo".
 */
import * as ImagePicker from 'expo-image-picker';
import { useCallback, useState } from 'react';

import { prepareImage, uploadWithStore } from '@/features/media/mediaApi';
import { UploadError } from '@/features/media/uploadMedia';
import type { MediaInfo, UploadUrlRequest } from '@/services/api/types';
import { useAppDispatch } from '@/store';

export type UploadSource = 'library' | 'camera';
export type UploadState =
  | { kind: 'idle' }
  | { kind: 'uploading' }
  | { kind: 'permissionDenied' }
  | { kind: 'rejected'; reason: string | null }
  | { kind: 'error'; error: unknown };

export function useImageUpload(mediaKind: UploadUrlRequest['kind']) {
  const dispatch = useAppDispatch();
  const [state, setState] = useState<UploadState>({ kind: 'idle' });

  const upload = useCallback(
    async (source: UploadSource): Promise<MediaInfo | null> => {
      if (source === 'camera') {
        const permission = await ImagePicker.requestCameraPermissionsAsync();
        if (!permission.granted) {
          setState({ kind: 'permissionDenied' });
          return null;
        }
      }
      const options: ImagePicker.ImagePickerOptions = { mediaTypes: ['images'], quality: 1, exif: false };
      const result =
        source === 'camera'
          ? await ImagePicker.launchCameraAsync(options)
          : await ImagePicker.launchImageLibraryAsync(options);
      if (result.canceled || !result.assets?.[0]) return null;
      const asset = result.assets[0];
      setState({ kind: 'uploading' });
      try {
        const prepared = await prepareImage(asset.uri, asset.width, asset.height);
        const media = await uploadWithStore(dispatch, mediaKind, prepared);
        setState({ kind: 'idle' });
        return media;
      } catch (error) {
        if (error instanceof UploadError && error.code === 'rejected') {
          setState({ kind: 'rejected', reason: error.media?.rejection_code ?? null });
        } else {
          setState({ kind: 'error', error });
        }
        return null;
      }
    },
    [dispatch, mediaKind],
  );

  return { upload, state, reset: () => setState({ kind: 'idle' }) };
}
