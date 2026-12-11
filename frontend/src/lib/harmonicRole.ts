import type { Translations } from './i18n';

/** The chord's tonic / subdominant / dominant role, with what it means. */
export function harmonicRoleName(fn: string | null | undefined, t: Translations): string | null {
  if (fn === 'tonic') return `${t.fnTonic} (${t.fnTonicDef})`;
  if (fn === 'subdominant') return `${t.fnSubdominant} (${t.fnSubdominantDef})`;
  if (fn === 'dominant') return `${t.fnDominant} (${t.fnDominantDef})`;
  return null;
}
