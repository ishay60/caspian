/**
 * Simplify chords by what they do, not by cutting letters off the symbol.
 *
 * - A diminished chord is a dominant 7th without its root: X dim = the 7th
 *   chord a major third below (D#dim = B7 minus B, G#dim7 = E7b9 minus E).
 *   https://www.fretjam.com/diminished-7th-substitution.html
 *   https://en.wikipedia.org/wiki/Diminished_seventh_chord
 *   So D#dim -> B7 keeps the pull to Em, which stripping to "D#" would lose.
 * - A half-diminished chord (Bm7b5) has the notes of Dm6 and is mostly the
 *   ii of a minor key, leading to V (https://en.wikipedia.org/wiki/Half-diminished_seventh_chord).
 *   Bm7b5 -> Dm keeps D F A and the same lead into V.
 * - A dominant with extensions (G9, G13, G7b9) keeps its 7th: G7, still pulls home.
 * - maj7 / 6 / add9 / m7 / m9 and sus chords become the plain triad.
 * - A slash chord loses its bass note.
 * Each change carries the reason, so the UI can say what is lost.
 */

import type { ChordAnalysis, Key, Section } from '../types';
import { parseChordRoot, pitchToName, transposePitch } from './transpose';

export type SimplifyReason = 'dim' | 'halfdim' | 'aug' | 'domExt' | 'sus' | 'color' | 'bass';

export interface Simplified {
  symbol: string;
  reasons: SimplifyReason[];
}

const DIM = new Set(['dim', 'dim7', '°', '°7', 'o', 'o7']);
const HALF_DIM = new Set(['m7b5', 'm7(b5)', 'ø', 'ø7', '-7b5', 'min7b5', 'mi7b5']);
const AUG = new Set(['aug', '+', '#5', '(#5)']);
const DOM_EXT = new Set([
  '9', '11', '13', '7b9', '7#9', '7b5', '7#5', '7#11', '7b13', '7(b9)', '7(#9)', '7(b5)', '7(#5)',
  '7(#11)', '7(b13)', '9#11', '13b9', '13#11', '7alt', 'alt', 'aug7', '+7', '7+',
]);
const DOM_SUS = new Set(['7sus4', '7sus', '7sus2', '9sus4', '9sus', '13sus4', '13sus']);
const SUS = new Set(['sus', 'sus4', 'sus2', '2', '4']);
const MAJOR_COLOR = new Set([
  'maj7', 'maj9', 'maj11', 'maj13', 'M7', 'M9', 'Δ', 'Δ7', 'Δ9', '6', '69', '6/9', 'add9', 'add2', 'add11', 'maj', 'M',
]);
const MINOR_COLOR = new Set([
  'm7', 'm9', 'm11', 'm13', 'm6', 'm69', 'm6/9', 'madd9', 'm(add9)', 'mmaj7', 'mM7', 'm(maj7)',
  '-7', '-9', '-6', 'min7', 'min9', 'mi7', 'min', '-', 'mi',
]);

const TEMPLATES: Record<string, number[]> = { '': [0, 4, 7], m: [0, 3, 7], '7': [0, 4, 7, 10] };

function split(rest: string): [string, string | undefined] {
  // 6/9 is a quality, not a slash chord
  for (const q of ['m6/9', '6/9']) {
    if (rest.startsWith(q)) {
      const tail = rest.slice(q.length);
      return [q, tail.startsWith('/') ? tail.slice(1) : undefined];
    }
  }
  const i = rest.indexOf('/');
  return i < 0 ? [rest, undefined] : [rest.slice(0, i), rest.slice(i + 1)];
}

/** The simpler chord with the same job, or null when the chord is already plain. */
export function simplifyChordSymbol(symbol: string, flats = false): Simplified | null {
  const [rootName, root, rest] = parseChordRoot(symbol);
  const [q, bass] = split(rest);
  const reasons: SimplifyReason[] = [];
  let newRoot = rootName;
  let newQ = q;

  if (DIM.has(q)) {
    newRoot = pitchToName(transposePitch(root, -4), flats);
    newQ = '7';
    reasons.push('dim');
  } else if (HALF_DIM.has(q)) {
    newRoot = pitchToName(transposePitch(root, 3), flats);
    newQ = 'm';
    reasons.push('halfdim');
  } else if (AUG.has(q)) {
    newQ = '';
    reasons.push('aug');
  } else if (DOM_EXT.has(q)) {
    newQ = '7';
    reasons.push('domExt');
  } else if (DOM_SUS.has(q)) {
    newQ = '7';
    reasons.push('sus');
  } else if (SUS.has(q)) {
    newQ = '';
    reasons.push('sus');
  } else if (MAJOR_COLOR.has(q)) {
    newQ = '';
    if (q !== 'maj' && q !== 'M') reasons.push('color');
  } else if (MINOR_COLOR.has(q)) {
    newQ = 'm';
    if (!['min', '-', 'mi'].includes(q)) reasons.push('color');
  } else if (!(q in TEMPLATES) && q !== '5') {
    return null; // a quality we don't know: leave it alone
  }

  if (bass !== undefined) reasons.push('bass');
  if (reasons.length === 0) return null;
  return { symbol: newRoot + newQ, reasons };
}

/** Pitch classes and root of a simplified symbol, for playback. */
export function simplifiedPitches(symbol: string): { root: number; pitches: number[] } {
  const [, root, rest] = parseChordRoot(symbol);
  const tpl = TEMPLATES[rest] ?? TEMPLATES[''];
  return { root, pitches: tpl.map(i => (root + i) % 12) };
}

// Readings that belong to the diminished chord itself, not to its stand-in.
const DIM_READINGS = ['chromatic_approach_from', 'chromatic_approach_to', 'rootless_dom7b9', 'common_tone_dim'];

/**
 * Re-read a simplified chord in its key, so it gets its own colour: B7 that
 * replaced D#dim in G is the dominant of Em (a secondary dominant), not a
 * diminished chord. In a minor key the major V (E7 in A minor) is diatonic,
 * from harmonic minor (https://en.wikipedia.org/wiki/Minor_scale#Harmonic_minor_scale).
 */
export function reclassify(c: ChordAnalysis, symbol: string, key: Key | null | undefined, flats = false): ChordAnalysis {
  const [rootName, root, q] = parseChordRoot(symbol);
  const { pitches } = simplifiedPitches(symbol);
  const base: ChordAnalysis = {
    ...c, symbol, root, bass: root, root_name: rootName, bass_name: rootName, pitches, is_inverted: false,
  };
  if (!key) return base;
  const minor = key.mode.includes('minor') || key.mode === 'aeolian';
  const harmonicV = minor && root === (key.root + 7) % 12 && q !== 'm';
  const diatonic = harmonicV || pitches.every(p => key.scale_pitches.includes(p));
  let interpretations = c.interpretations.filter(i => !DIM_READINGS.includes(i.type) && i.type !== 'secondary_dominant');
  let secondary: string | null = null;
  if (diatonic) {
    interpretations = interpretations.filter(i => i.type !== 'borrowed');
  } else if (q === '7') {
    const target = (root + 5) % 12;
    if (target !== key.root && key.scale_pitches.includes(target)) {
      secondary = `V7/${pitchToName(target, flats)}`;
      interpretations = [...interpretations, { type: 'secondary_dominant', detail: `V7 of ${pitchToName(target, flats)}`, confidence: 0.9 }];
    }
  }
  return {
    ...base,
    is_diatonic: diatonic,
    local_diatonic: diatonic ? base.local_diatonic : false,
    secondary_dominant: secondary,
    interpretations,
  };
}

/** A section with every chord replaced by its simpler stand-in. */
export function simplifySection(section: Section, flats = false, songKey?: Key | null): Section {
  const sym = (s: string) => simplifyChordSymbol(s, flats)?.symbol ?? s;
  const key = section.key ?? songKey;
  return {
    ...section,
    chords: section.chords.map(c => {
      const simple = simplifyChordSymbol(c.symbol, flats);
      if (!simple) return c;
      return reclassify(c, simple.symbol, c.local_key ?? key, flats);
    }),
    lines: section.lines?.map(l => ({ ...l, chords: l.chords.map(([col, s]) => [col, sym(s)] as [number, string]) })),
    bass_line: section.bass_line?.map(bn => ({ ...bn, chord_symbol: sym(bn.chord_symbol) })),
  };
}

/** The distinct changes in a song, in order of first appearance. */
export function simplifyChanges(symbols: string[], flats = false): { from: string; to: string; reasons: SimplifyReason[] }[] {
  const seen = new Set<string>();
  const out: { from: string; to: string; reasons: SimplifyReason[] }[] = [];
  for (const s of symbols) {
    if (seen.has(s)) continue;
    seen.add(s);
    const simple = simplifyChordSymbol(s, flats);
    if (simple) out.push({ from: s, to: simple.symbol, reasons: simple.reasons });
  }
  return out;
}
