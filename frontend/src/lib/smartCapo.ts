/**
 * Smart capo: the capo fret whose chord shapes are easiest to play.
 *
 * With a capo at fret N, a chord that sounds as X is played with the shape of
 * X moved down N semitones (capo 3 + G shape = Bb). Guitarists use a capo to
 * play in other keys with open chords (https://en.wikipedia.org/wiki/Open_chord).
 * Open shapes cost nothing; F, B and Bm need a partial barre
 * (https://playguitar.com/all-open-guitar-chords/); every other shape of a
 * plain chord is a barre chord. Chords whose shape doesn't depend on the fret
 * in a simple way (dim, aug, 9ths...) cost the same at every fret, so they
 * don't move the choice.
 */

import { parseChordRoot, pitchToName, transposePitch } from './transpose';

/** Open shapes (standard tuning) by quality, as root pitch classes. */
const OPEN: Record<string, number[]> = {
  '': [0, 9, 7, 4, 2],                 // C A G E D
  m: [9, 4, 2],                        // Am Em Dm
  '7': [9, 11, 0, 2, 4, 7],            // A7 B7 C7 D7 E7 G7
  m7: [9, 4, 2, 11],                   // Am7 Em7 Dm7 Bm7 (x20202)
  maj7: [0, 2, 5, 7, 9, 4],            // Cmaj7 Dmaj7 Fmaj7 Gmaj7 Amaj7 Emaj7
  sus2: [9, 2, 4],                     // Asus2 Dsus2 Esus2
  sus4: [9, 2, 4],                     // Asus4 Dsus4 Esus4
  add9: [0, 7, 2],                     // Cadd9 Gadd9 Dadd9
  '6': [0, 2, 4, 7, 9],
  m6: [9, 4, 2],
  '5': [4, 9, 2, 7],                   // power chords on open strings
};
/** Partial barre: F and B, Bm (playguitar.com). */
const PARTIAL: Record<string, number[]> = { '': [5, 11], m: [11, 0] };

const QUALITY_ALIASES: Record<string, string> = {
  maj: '', M: '', min: 'm', '-': 'm', mi: 'm', dom7: '7', M7: 'maj7', 'Δ': 'maj7', 'Δ7': 'maj7',
  'm7': 'm7', 'min7': 'm7', '-7': 'm7', sus: 'sus4', '2': 'sus2', add2: 'add9',
};

function quality(remainder: string): string {
  const q = remainder.split('/')[0];
  return QUALITY_ALIASES[q] ?? q;
}

/** 0 open shape, 1 partial barre, 2 barre; null = shape cost doesn't depend on the fret. */
export function shapeCost(symbol: string): number | null {
  const [, root, rest] = parseChordRoot(symbol);
  const q = quality(rest);
  if (!(q in OPEN)) return null;
  if (OPEN[q].includes(root)) return 0;
  if (PARTIAL[q]?.includes(root)) return 1;
  return 2;
}

/** A chord symbol moved down `fret` semitones: the shape to play with a capo there. */
export function shapeFor(symbol: string, fret: number, flats = false): string {
  if (fret === 0) return symbol;
  const [, root, rest] = parseChordRoot(symbol);
  const [q, bass] = rest.split('/');
  const shapeRoot = pitchToName(transposePitch(root, -fret), flats);
  if (bass === undefined) return shapeRoot + q;
  const [, bassPc] = parseChordRoot(bass);
  return `${shapeRoot}${q}/${pitchToName(transposePitch(bassPc, -fret), flats)}`;
}

export interface CapoOption {
  fret: number;
  /** Total cost over every chord played (repeats count). */
  cost: number;
  /** Distinct shapes that need a barre (full or partial). */
  barres: string[];
}

/** Every capo fret 0..maxFret for these sounding chords, easiest first (ties: lower fret). */
export function rankCapos(symbols: string[], maxFret = 7): CapoOption[] {
  const out: CapoOption[] = [];
  for (let fret = 0; fret <= maxFret; fret++) {
    let cost = 0;
    const barres = new Set<string>();
    for (const s of symbols) {
      const shape = shapeFor(s, fret);
      const c = shapeCost(shape);
      if (c === null) continue;
      cost += c;
      if (c > 0) barres.add(shape.split('/')[0]);
    }
    out.push({ fret, cost, barres: [...barres] });
  }
  return out.sort((a, b) => a.cost - b.cost || a.fret - b.fret);
}

/**
 * The capo to suggest for chords that sound as `symbols` while the player
 * uses capo `current`: the easiest fret, if it needs fewer barre shapes than now.
 */
export function suggestCapo(symbols: string[], current: number): { best: CapoOption; now: CapoOption } | null {
  const ranked = rankCapos(symbols);
  const now = ranked.find(o => o.fret === current);
  const best = ranked[0];
  if (!now || !best || best.fret === current) return null;
  if (best.barres.length >= now.barres.length || best.cost >= now.cost) return null;
  return { best, now };
}
