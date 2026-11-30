/** Friendly aliases over the generated OpenAPI schema (regenerate with `npm run api:generate`). */
import type { components } from './schema';

type S = components['schemas'];

export type User = S['UserOut'];
export type TokenPair = S['TokenPair'];
export type SessionInfo = S['SessionOut'];
export type ConsentSummary = S['ConsentSummaryOut'];
export type ConsentState = S['ConsentStateOut'];
export type ConsentChange = S['ConsentChange'];
export type ConsentPurpose = S['ConsentPurpose'];
export type LegalDocument = S['LegalDocumentOut'];
export type MediaInfo = S['MediaOut'];
export type UploadUrl = S['UploadUrlOut'];
export type UploadUrlRequest = S['UploadUrlIn'];
export type UserPatch = S['UserPatch'];
export type DeviceInfo = S['DeviceInfo'];
