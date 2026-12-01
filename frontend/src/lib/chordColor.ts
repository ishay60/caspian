import type { ChordAnalysis } from '../types';
import type { Translations } from './i18n';

/** The five harmonic functions Caspian colours. Everything else is neutral. */
export type HarmonicFunction = 'diatonic' | 'secondary_dominant' | 'borrowed' | 'diminished' | 'deceptive' | 'other';

const DIM_TYPES = ['chromatic_approach_from', 'chromatic_approach_to', 'rootless_dom7b9', 'common_tone_dim'];

/** Classify a chord. Order matters: the most specific reading wins. */
export function getChordFunction(chord: ChordAnalysis): HarmonicFunction {
  if (chord.deceptive_resolution) return 'deceptive';
  if (chord.interpretations.some(i => i.type === 'secondary_dominant')) return 'secondary_dominant';
  if (chord.interpretations.some(i => DIM_TYPES.includes(i.type))) return 'diminished';
  if (chord.interpretations.some(i => i.type === 'borrowed')) return 'borrowed';
  if (chord.is_diatonic) return 'diatonic';
  return 'other';
}

export const FUNCTION_VAR: Record<HarmonicFunction, string> = {
  diatonic: 'var(--color-diatonic)',
  secondary_dominant: 'var(--color-secondary-dom)',
  borrowed: 'var(--color-borrowed)',
  diminished: 'var(--color-diminished)',
  deceptive: 'var(--color-deceptive)',
  other: 'var(--color-neutral)',
};

/** Legend order and copy for the five coloured functions. */
export function harmonicFunctions(t: Translations) {
  return [
    { id: 'diatonic' as const, name: t.diatonic, def: t.diatonicDef },
    { id: 'secondary_dominant' as const, name: t.secondaryDominantFull, def: t.secDomDef },
    { id: 'borrowed' as const, name: t.borrowed, def: t.borrowedDef },
    { id: 'diminished' as const, name: t.diminishedFull, def: t.dimDef },
    { id: 'deceptive' as const, name: t.deceptive, def: t.deceptiveDef },
  ].map(f => ({ ...f, color: FUNCTION_VAR[f.id] }));
}

/** Get the theme color for a chord based on its analysis properties. */
export function getChordColor(chord: ChordAnalysis): string {
  return FUNCTION_VAR[getChordFunction(chord)];
}
