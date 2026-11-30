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

// Phase 2 — studio
export type SignedImage = S['SignedImage'];
export type ReferenceProfile = S['ReferenceProfileOut'];
export type ReferenceProfileIn = S['ReferenceProfileIn'];
export type Destination = S['DestinationOut'];
export type SceneAnalysis = S['SceneAnalysisResult'];
export type Style = S['StyleOut'];
export type PoseTemplate = S['PoseTemplateOut'];
export type PoseTemplateDetail = S['PoseTemplateDetailOut'];
export type PhotoshootIn = S['PhotoshootIn'];
export type Photoshoot = S['PhotoshootOut'];
export type GenerationJob = S['GenerationJobOut'];
export type GeneratedPose = S['GeneratedPoseOut'];
export type PoseDetail = S['PoseDetailOut'];
export type PoseInstructions = S['PoseInstructionsContent'];
export type Capture = S['CaptureOut'];
export type CaptureIn = S['CaptureIn'];
export type CreditBalance = S['CreditBalanceOut'];
export type LedgerEntry = S['LedgerEntryOut'];
export type Page<T> = { items: T[]; next_cursor?: string | null };
