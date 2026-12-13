/**
 * A plain-language "why" for one chord, and the plain chord to hear it against.
 *
 * Built only from what the analysis already found (function, numeral,
 * secondary dominant, borrowing source, deceptive resolution), so it never
 * claims more than the analysis does.
 */

import type { ChordAnalysis, Key } from '../types';
import type { Translations } from './i18n';
import { getChordFunction } from './chordColor';

const MODES = [
  'major', 'natural_minor', 'harmonic_minor', 'melodic_minor',
  'dorian', 'phrygian', 'phrygian_dominant', 'lydian', 'mixolydian', 'locrian',
] as const;

function fill(template: string, values: Record<string, string>): string {
  return template.replace(/\{(\w+)\}/g, (m, k: string) => values[k] ?? m);
}

function modeName(mode: string, t: Translations): string {
  return (t as Record<string, string>)[mode] ?? mode.replace(/_/g, ' ');
}

export function keyName(key: Key, t: Translations): string {
  return `${key.root_name} ${modeName(key.mode, t)}`;
}

/** "Borrowed from C Natural Minor" -> "C" + the mode in the user's language. */
function borrowedSource(detail: string, t: Translations): string | null {
  const m = detail.match(/^Borrowed from (\S+) (.+)$/);
  if (!m) return null;
  const en: Record<string, string> = {
    major: 'Major', natural_minor: 'Natural Minor', harmonic_minor: 'Harmonic Minor',
    melodic_minor: 'Melodic Minor', dorian: 'Dorian', phrygian: 'Phrygian',
    phrygian_dominant: 'Phrygian Dominant', lydian: 'Lydian', mixolydian: 'Mixolydian', locrian: 'Locrian',
  };
  const mode = MODES.find(k => en[k].toLowerCase() === m[2].trim().toLowerCase());
  return `${m[1]} ${mode ? modeName(mode, t) : m[2]}`;
}

const NAMES_SHARP = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
const LETTER: Record<string, number> = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };

/** The pitch class of a chord symbol's root ("Dm7" -> 2, "Bb" -> 10), or null. */
export function rootPc(symbol: string): number | null {
  const m = symbol.match(/^([A-G])(#|b|♯|♭)?/);
  if (!m) return null;
  const acc = m[2] === '#' || m[2] === '♯' ? 1 : m[2] === 'b' || m[2] === '♭' ? -1 : 0;
  return (LETTER[m[1]] + acc + 12) % 12;
}

/**
 * The chord the key itself has on this chord's root (D7 in C -> Dm, Fm in C -> F),
 * for "hear the difference". Only for chords outside the key whose root is a
 * scale note; null otherwise.
 */
export function plainChord(chord: ChordAnalysis, key: Key): { symbol: string; root: number; bass: number; pitches: number[] } | null {
  if (chord.is_diatonic || chord.local_diatonic) return null;
  const scale = key.scale_pitches.map(p => ((p % 12) + 12) % 12);
  const deg = scale.indexOf(((chord.root % 12) + 12) % 12);
  if (deg < 0 || scale.length !== 7) return null;
  const root = scale[deg];
  const third = scale[(deg + 2) % 7];
  const fifth = scale[(deg + 4) % 7];
  const i3 = (third - root + 12) % 12;
  const i5 = (fifth - root + 12) % 12;
  const suffix = i3 === 4 && i5 === 7 ? '' : i3 === 3 && i5 === 7 ? 'm' : i3 === 3 && i5 === 6 ? 'dim' : i3 === 4 && i5 === 8 ? 'aug' : null;
  if (suffix === null) return null;
  // Spell the root as the chord does (Bb stays Bb).
  const name = chord.root_name || NAMES_SHARP[root];
  const symbol = name + suffix;
  if (symbol === chord.symbol) return null;
  return { symbol, root, bass: root, pitches: [root, third, fifth] };
}

/** One or two plain sentences on why this chord is coloured as it is. */
export function chordWhy(
  chord: ChordAnalysis,
  key: Key,
  t: Translations,
  prev?: string,
  next?: string,
): string {
  const v: Record<string, string> = {
    chord: chord.symbol,
    numeral: chord.local_numeral ?? chord.roman_numeral,
    key: keyName(chord.local_key ?? key, t),
    tonic: (chord.local_key ?? key).root_name + (/minor|dorian|phrygian|locrian/.test((chord.local_key ?? key).mode) ? 'm' : ''),
    prev: prev ?? '',
    next: next ?? '',
  };
  if (chord.deceptive_resolution) {
    // "Deceptive: G7 expected → C, got → Am": name the chord the analysis found, not just the next one (G G7 Am).
    const got = chord.deceptive_resolution.match(/got\s*→\s*(\S+)/)?.[1] ?? next;
    if (got) return fill(t.whyDeceptive, { ...v, next: got });
  }
  const fn = getChordFunction(chord);
  if (fn === 'diatonic') {
    if (chord.harmonic_function === 'tonic') return fill(t.whyTonic, v);
    if (chord.harmonic_function === 'subdominant') return fill(t.whySubdominant, v);
    if (chord.harmonic_function === 'dominant') return fill(t.whyDominant, v);
    return fill(t.whyDiatonic, v);
  }
  if (fn === 'secondary_dominant') {
    const target = chord.secondary_dominant?.split('/')[1];
    const targetRoot = (chord.root + 5) % 12;
    if (next && rootPc(next) === targetRoot) return fill(t.whySecDomNext, { ...v, target: next });
    return fill(t.whySecDom, { ...v, target: target ?? '' });
  }
  if (fn === 'borrowed') {
    const detail = chord.interpretations.find(i => i.type === 'borrowed')?.detail ?? '';
    const source = borrowedSource(detail, t);
    if (source) return fill(t.whyBorrowed, { ...v, source });
  }
  if (fn === 'diminished') {
    if (prev && next) return fill(t.whyPassing, v);
    return fill(t.whyDiminished, v);
  }
  return fill(t.whyOther, v);
}
