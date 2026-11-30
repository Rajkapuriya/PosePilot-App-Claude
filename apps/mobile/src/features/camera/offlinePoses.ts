/**
 * Pose pack bundled with the app (generated: `python -m app.cli export-poses`), so guided capture
 * works with no connection. A backend test fails if this copy is out of date.
 */
import pack from './offlinePoses.json';
import { fitToPortrait, targetPose, type Pose } from './pose';

export interface OfflinePose {
  slug: string;
  title: string;
  description: string;
  posture: 'standing' | 'seated' | 'leaning' | 'walking';
  difficulty: 'easy' | 'medium' | 'hard';
  orientation: 'portrait' | 'landscape' | 'any';
  participants_max: number;
  accessibility_tags: string[];
  safety_tags: string[];
  target_keypoints: unknown;
  guidance: { subject_steps: string[]; camera: { framing: string } };
}

export const OFFLINE_POSES = pack.poses as unknown as OfflinePose[];

export function offlinePose(slug: string | undefined): OfflinePose | undefined {
  return OFFLINE_POSES.find((p) => p.slug === slug);
}

export interface GuidedTarget {
  /** null → this pose cannot be matched live (e.g. two people): show steps only. */
  pose: Pose | null;
  /** Thighs point at the camera when seated, so only the upper body can be judged fairly. */
  upperOnly: boolean;
}

export function guidedTarget(p: OfflinePose): GuidedTarget {
  const raw = targetPose(p.target_keypoints);
  const framing = p.guidance.camera.framing;
  return {
    pose: raw ? fitToPortrait(raw, p.orientation === 'landscape') : null,
    upperOnly: p.posture === 'seated' || framing === 'half_body' || framing === 'close_up',
  };
}
