/**
 * Guitar shapes a player would actually use, for any chord symbol on a sheet.
 *
 * Open-position chords come from a fixed table; everything else uses the two
 * movable barre families (root on the 6th string, "E shape", and root on the
 * 5th string, "A shape"), choosing the one lower on the neck. Slash chords put
 * the bass note on the lowest string that can reach it.
 *
 * Checked against published charts (13 Dec 2026):
 * - open chords: https://tmbw.net/wiki/Guitar_Chords
 * - m7b5 (3x332x, x-r-r+1-r-r+1): https://fachords.com/guitar-chord/g/m7b5
 * - dim7 on the 5th string (x2313x = B F Ab D): https://justinguitar.com/guitar-lessons/10-basic-jazz-chords-ja-001
 * Every shape is also checked note by note in chordShapes.test.ts: it sounds
 * only chord tones, has the root (or the slash bass) lowest, and keeps the
 * 3rd and 7th that give the chord its name.
 */

import { parseChordRoot } from './transpose';

/** Frets from the low E string to the high e string. null = not played, 0 = open. */
export type Frets = (number | null)[];

export interface ChordShape {
  frets: Frets;
  /** Barre: the fret and the strings (indices) it covers. */
  barre?: { fret: number; from: number; to: number };
  /** The quality as recognised, for tests and labels. */
  quality: string;
}

const TUNING = [4, 9, 2, 7, 11, 4]; // E A D G B E as pitch classes

/** Chord-symbol suffixes, normalised to one name per sound. */
const QUALITY_ALIASES: Record<string, string> = {
  '': 'maj', 'maj': 'maj', 'M': 'maj', 'major': 'maj',
  'm': 'm', 'min': 'm', 'mi': 'm', '-': 'm',
  '7': '7', 'dom7': '7',
  'maj7': 'maj7', 'M7': 'maj7', 'Maj7': 'maj7', 'ma7': 'maj7', 'Δ': 'maj7', 'Δ7': 'maj7', 'j7': 'maj7',
  'm7': 'm7', 'min7': 'm7', 'mi7': 'm7', '-7': 'm7',
  'm7b5': 'm7b5', 'ø': 'm7b5', 'ø7': 'm7b5', '-7b5': 'm7b5', 'min7b5': 'm7b5', 'mi7b5': 'm7b5', 'm7-5': 'm7b5',
  'dim': 'dim', '°': 'dim', 'o': 'dim', 'mb5': 'dim',
  'dim7': 'dim7', '°7': 'dim7', 'o7': 'dim7',
  'aug': 'aug', '+': 'aug', '#5': 'aug', '+5': 'aug',
  'sus4': 'sus4', 'sus': 'sus4',
  'sus2': 'sus2', '2': 'sus2',
  '7sus4': '7sus4', '7sus': '7sus4', 'sus7': '7sus4',
  '6': '6', 'maj6': '6', 'M6': '6',
  'm6': 'm6', 'min6': 'm6', '-6': 'm6',
  '9': '9', 'dom9': '9',
  'maj9': 'maj9', 'M9': 'maj9',
  'm9': 'm9', 'min9': 'm9', '-9': 'm9',
  'add9': 'add9', 'add2': 'add9',
  '13': '13',
  '7b9': '7b9', '7-9': '7b9',
  '7#9': '7#9', '7+9': '7#9',
  '5': '5',
  'mmaj7': 'mmaj7', 'mM7': 'mmaj7', 'm/maj7': 'mmaj7', 'minmaj7': 'mmaj7', 'm(maj7)': 'mmaj7',
};

/** Chord tones as semitones above the root; the ones a shape must keep are marked. */
export const QUALITY_TONES: Record<string, { tones: number[]; must: number[] }> = {
  maj: { tones: [0, 4, 7], must: [0, 4] },
  m: { tones: [0, 3, 7], must: [0, 3] },
  '7': { tones: [0, 4, 7, 10], must: [0, 4, 10] },
  maj7: { tones: [0, 4, 7, 11], must: [0, 4, 11] },
  m7: { tones: [0, 3, 7, 10], must: [0, 3, 10] },
  m7b5: { tones: [0, 3, 6, 10], must: [0, 3, 6, 10] },
  dim: { tones: [0, 3, 6], must: [0, 3, 6] },
  dim7: { tones: [0, 3, 6, 9], must: [0, 3, 6, 9] },
  aug: { tones: [0, 4, 8], must: [0, 4, 8] },
  sus4: { tones: [0, 5, 7], must: [0, 5] },
  sus2: { tones: [0, 2, 7], must: [0, 2] },
  '7sus4': { tones: [0, 5, 7, 10], must: [0, 5, 10] },
  '6': { tones: [0, 4, 7, 9], must: [0, 4, 9] },
  m6: { tones: [0, 3, 7, 9], must: [0, 3, 9] },
  '9': { tones: [0, 4, 7, 10, 2], must: [0, 4, 10, 2] },
  maj9: { tones: [0, 4, 7, 11, 2], must: [0, 4, 11, 2] },
  m9: { tones: [0, 3, 7, 10, 2], must: [0, 3, 10, 2] },
  add9: { tones: [0, 4, 7, 2], must: [0, 4, 2] },
  '13': { tones: [0, 4, 7, 10, 2, 9], must: [0, 4, 10, 9] },
  '7b9': { tones: [0, 4, 7, 10, 1], must: [0, 4, 10, 1] },
  '7#9': { tones: [0, 4, 7, 10, 3], must: [0, 4, 10, 3] },
  '5': { tones: [0, 7], must: [0, 7] },
  mmaj7: { tones: [0, 3, 7, 11], must: [0, 3, 11] },
};

/** Movable shapes: fret offsets from the root's fret, low E to high e. */
const ON_6TH: Record<string, Frets> = {
  maj: [0, 2, 2, 1, 0, 0],
  m: [0, 2, 2, 0, 0, 0],
  '7': [0, 2, 0, 1, 0, 0],
  maj7: [0, null, 1, 1, 0, null],
  m7: [0, 2, 0, 0, 0, 0],
  m7b5: [0, null, 0, 0, -1, null],
  dim: [0, 1, 2, 0, null, null],
  dim7: [0, null, -1, 0, -1, null],
  aug: [0, 3, 2, 1, 1, 0],
  sus4: [0, 2, 2, 2, 0, 0],
  '7sus4': [0, 2, 0, 2, 0, 0],
  '6': [0, null, -1, 1, 0, null],
  m6: [0, null, -1, 0, 0, null],
  '9': [0, null, 0, 1, 0, 2],
  '13': [0, null, 0, 1, 2, null],
  '5': [0, 2, 2, null, null, null],
  mmaj7: [0, 2, 1, 0, 0, 0],
};

const ON_5TH: Record<string, Frets> = {
  maj: [null, 0, 2, 2, 2, 0],
  m: [null, 0, 2, 2, 1, 0],
  '7': [null, 0, 2, 0, 2, 0],
  maj7: [null, 0, 2, 1, 2, 0],
  m7: [null, 0, 2, 0, 1, 0],
  m7b5: [null, 0, 1, 0, 1, null],
  dim: [null, 0, 1, 2, 1, null],
  dim7: [null, 0, 1, -1, 1, null],
  aug: [null, 0, -1, -2, -2, null],
  sus4: [null, 0, 2, 2, 3, 0],
  sus2: [null, 0, 2, 2, 0, 0],
  '7sus4': [null, 0, 2, 0, 3, 0],
  '6': [null, 0, 2, 2, 2, 2],
  m6: [null, 0, -2, -1, -2, null],
  '9': [null, 0, -1, 0, 0, 0],
  maj9: [null, 0, -1, 1, 0, null],
  m9: [null, 0, -2, 0, 0, null],
  '13': [null, 0, -1, 0, 2, 2],
  '7b9': [null, 0, -1, 0, -1, null],
  '7#9': [null, 0, -1, 0, 1, null],
  '5': [null, 0, 2, 2, null, null],
  mmaj7: [null, 0, 2, 1, 1, 0],
};

/** Open-position chords, as printed in beginner charts. Key: pitch class + quality. */
const OPEN: Record<string, string> = {
  '9:maj': 'x02220', '9:m': 'x02210', '9:7': 'x02020', '9:6': 'x02222', '9:m7': 'x02010',
  '9:maj7': 'x02120', '9:sus2': 'x02200', '9:sus4': 'x02230', '9:7sus4': 'x02030', '9:5': 'x022xx',
  '11:7': 'x21202',
  '0:maj': 'x32010', '0:7': 'x32310', '0:maj7': 'x32000', '0:add9': 'x32030',
  '2:maj': 'xx0232', '2:m': 'xx0231', '2:7': 'xx0212', '2:m7': 'xx0211', '2:maj7': 'xx0222',
  '2:sus2': 'xx0230', '2:sus4': 'xx0233',
  '4:maj': '022100', '4:m': '022000', '4:7': '020100', '4:m7': '022030', '4:sus4': '022200',
  '4:add9': '022102', '4:5': '022xxx',
  '5:maj7': 'xx3210',
  '7:maj': '320003', '7:7': '320001', '7:maj7': '320002',
};

function parseFrets(s: string): Frets {
  return [...s].map(ch => (ch === 'x' ? null : Number(ch)));
}

/** The quality name for a chord's suffix (after the root, before any /bass), or null. */
export function chordQuality(suffix: string): string | null {
  const s = suffix.replace(/[()]/g, '').trim();
  return QUALITY_ALIASES[s] ?? QUALITY_ALIASES[s.replace(/^min/, 'm')] ?? null;
}

const pc = (n: number) => ((n % 12) + 12) % 12;

/** Place a movable shape with its root on `string` (0 = low E, 1 = A). */
function place(offsets: Frets, rootPc: number, string: number): Frets {
  let r = pc(rootPc - TUNING[string]);
  const low = Math.min(...offsets.filter((o): o is number => o !== null));
  if (r + low < 0) r += 12;
  return offsets.map(o => (o === null ? null : r + o));
}

const highest = (f: Frets) => Math.max(0, ...f.filter((x): x is number => x !== null));

function withBarre(frets: Frets, quality: string): ChordShape {
  const played = frets.map((f, i) => [f, i] as const).filter(([f]) => f !== null && f > 0) as [number, number][];
  if (played.length === 0) return { frets, quality };
  const min = Math.min(...played.map(([f]) => f));
  const at = played.filter(([f]) => f === min).map(([, i]) => i);
  // A barre: the lowest fret held across at least four strings, in a shape with no
  // open strings (open A, x02220, is fingered, not barred).
  const hasOpen = frets.some(f => f === 0);
  if (!hasOpen && at.length >= 2 && at[at.length - 1] - at[0] >= 3 && min > 0) {
    const from = at[0], to = at[at.length - 1];
    const gap = frets.slice(from, to + 1).some(f => f === null || f === 0 || f < min);
    if (!gap) return { frets, quality, barre: { fret: min, from, to } };
  }
  return { frets, quality };
}

/** Lowest sounding pitch class of a shape. */
export function bassOf(frets: Frets): number | null {
  for (let s = 0; s < 6; s++) if (frets[s] !== null) return pc(TUNING[s] + frets[s]!);
  return null;
}

/** Pitch classes a shape sounds. */
export function notesOf(frets: Frets): number[] {
  return frets.flatMap((f, s) => (f === null ? [] : [pc(TUNING[s] + f)]));
}

/** Put a slash chord's bass on the lowest string that can take it near the shape. */
function addBass(frets: Frets, bassPc: number, rootPc: number): Frets | null {
  if (bassOf(frets) === bassPc) return frets;
  const keepsRoot = (f: Frets) => notesOf(f).includes(rootPc);
  const held = frets.filter((f): f is number => f !== null && f > 0);
  const lo = held.length ? Math.min(...held) : 0;
  const hi = held.length ? Math.max(...held) : 3;
  const first = frets.findIndex(f => f !== null);
  // 1. A string below the shape (or its lowest string) takes the bass note.
  for (let s = 0; s <= Math.min(1, first); s++) {
    for (const fret of [pc(bassPc - TUNING[s]), pc(bassPc - TUNING[s]) + 12]) {
      const reachable = fret === 0 || Math.max(hi, fret) - Math.min(lo || fret, fret) <= 3;
      if (!reachable) continue;
      const out = frets.slice();
      out[s] = fret;
      for (let m = 0; m < s; m++) out[m] = null;
      if (keepsRoot(out)) return out;
    }
  }
  // 2. The shape already plays the bass note low down: stop the strings under it (G/B = x20003).
  for (let s = first + 1; s < Math.min(6, first + 3); s++) {
    const f = frets[s];
    if (f === null || pc(TUNING[s] + f) !== bassPc) continue;
    const out = frets.map((x, i) => (i < s ? null : x));
    if (keepsRoot(out) && notesOf(out).length >= 3) return out;
  }
  return null;
}

/**
 * A playable shape for a chord symbol, or null when the quality isn't one we
 * have a shape for (the caller can fall back to a computed voicing).
 */
export function chordShape(symbol: string): ChordShape | null {
  const [main, bassName] = symbol.split('/');
  const [, root, suffix] = parseChordRoot(main.trim());
  const quality = chordQuality(suffix);
  if (!quality) return null;
  const rootPc = pc(root);

  const options: Frets[] = [];
  const open = OPEN[`${rootPc}:${quality}`];
  if (open) options.push(parseFrets(open));
  if (ON_6TH[quality]) options.push(place(ON_6TH[quality], rootPc, 0));
  if (ON_5TH[quality]) options.push(place(ON_5TH[quality], rootPc, 1));
  if (options.length === 0) return null;

  let bassPc: number | null = null;
  if (bassName) {
    const [, b, rest] = parseChordRoot(bassName.trim());
    if (rest.trim() === '') bassPc = pc(b);
  }

  // Open shapes first, then the lower of the two barre shapes.
  const ranked = options
    .map((f, i) => ({ f, i, isOpen: open !== undefined && i === 0 }))
    .sort((a, b) => Number(b.isOpen) - Number(a.isOpen) || highest(a.f) - highest(b.f));

  for (const { f } of ranked) {
    const frets = bassPc === null || bassPc === rootPc ? f : addBass(f, bassPc, rootPc);
    if (frets) return withBarre(frets, quality);
  }
  // No shape can take this bass: show the chord itself.
  return withBarre(ranked[0].f, quality);
}
