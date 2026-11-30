/** Maps the Explore screen's quick filters to pose-library query parameters. */
import type { TemplateFilters } from './studioApi';

export type FilterKey = 'seated' | 'wheelchair' | 'couples' | 'easy' | 'saved';
export const FILTERS: FilterKey[] = ['seated', 'wheelchair', 'couples', 'easy', 'saved'];

export function toQuery(active: Set<FilterKey>, q: string): TemplateFilters {
  return {
    posture: active.has('seated') ? 'seated' : undefined,
    accessibility: active.has('wheelchair') ? ['wheelchair_friendly'] : undefined,
    participants: active.has('couples') ? 2 : undefined,
    max_difficulty: active.has('easy') ? 'easy' : undefined,
    favorites: active.has('saved') || undefined,
    q: q.trim() || undefined,
  };
}
