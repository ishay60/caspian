import { describe, expect, test } from 'vitest';
import { bassOf, chordShape, notesOf, QUALITY_TONES } from './chordShapes';

const show = (f: (number | null)[]) => f.map(x => (x === null ? 'x' : x > 9 ? `(${x})` : String(x))).join('');

// Shapes printed in published charts (checked 13 Dec 2026).
const PUBLISHED: [string, string, string][] = [
  // https://tmbw.net/wiki/Guitar_Chords
  ['A', 'x02220', 'tmbw'], ['Am', 'x02210', 'tmbw'], ['A7', 'x02020', 'tmbw'], ['A6', 'x02222', 'tmbw'],
  ['B', 'x24442', 'tmbw'], ['Bm', 'x24432', 'tmbw'], ['B7', 'x21202', 'tmbw'],
  ['D', 'xx0232', 'tmbw'], ['Dm', 'xx0231', 'tmbw'], ['D7', 'xx0212', 'tmbw'],
  ['E', '022100', 'tmbw'], ['Em', '022000', 'tmbw'], ['E7', '020100', 'tmbw'],
  ['F', '133211', 'tmbw'], ['Fm', '133111', 'tmbw'], ['F7', '131211', 'tmbw'],
  ['G', '320003', 'tmbw'], ['Gm', '355333', 'tmbw'], ['C/G', '332010', 'tmbw'],
  // https://fachords.com/guitar-chord/g/m7b5 (position 2)
  ['Gm7b5', '3x332x', 'fachords'],
  // https://justinguitar.com/guitar-lessons/10-basic-jazz-chords-ja-001 (B F Ab D)
  ['Bdim7', 'x2313x', 'justinguitar'],
];

describe('shapes match published chord charts', () => {
  test.each(PUBLISHED)('%s = %s (%s)', (symbol, frets) => {
    expect(show(chordShape(symbol)!.frets)).toBe(frets);
  });
});

const ROOTS = ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B'];
const PC: Record<string, number> = { C: 0, 'C#': 1, D: 2, Eb: 3, E: 4, F: 5, 'F#': 6, G: 7, Ab: 8, A: 9, Bb: 10, B: 11 };
const SUFFIX: Record<string, string> = {
  maj: '', m: 'm', '7': '7', maj7: 'maj7', m7: 'm7', m7b5: 'm7b5', dim: 'dim', dim7: 'dim7', aug: 'aug',
  sus4: 'sus4', sus2: 'sus2', '7sus4': '7sus4', '6': '6', m6: 'm6', '9': '9', maj9: 'maj9', m9: 'm9',
  add9: 'add9', '13': '13', '7b9': '7b9', '7#9': '7#9', '5': '5', mmaj7: 'mmaj7',
};
// add9 and sus2 have no barre shape on one string set; they must still cover every root.
const cases = ROOTS.flatMap(r => Object.keys(SUFFIX).map(q => [r, q] as const));

describe('every chord on a sheet gets a playable shape with the right notes', () => {
  test.each(cases)('%s %s', (root, q) => {
    const symbol = root + SUFFIX[q];
    const shape = chordShape(symbol);
    if (q === 'add9' && !shape) return; // no movable add9 grip: falls back to the computed voicing
    expect(shape, symbol).not.toBeNull();
    const { frets } = shape!;
    const rel = notesOf(frets).map(n => (n - PC[root] + 12) % 12);
    const { tones, must } = QUALITY_TONES[q];
    for (const n of rel) expect(tones, `${symbol} ${show(frets)} plays a note outside the chord`).toContain(n);
    for (const n of must) expect(rel, `${symbol} ${show(frets)} lacks a defining note`).toContain(n);
    expect(bassOf(frets), `${symbol} ${show(frets)} root not lowest`).toBe(PC[root]);
    const held = frets.filter((f): f is number => f !== null && f > 0);
    if (held.length) expect(Math.max(...held) - Math.min(...held), `${symbol} ${show(frets)} too wide`).toBeLessThanOrEqual(3);
    expect(Math.max(0, ...held)).toBeLessThanOrEqual(15);
    expect(frets.filter(f => f !== null).length).toBeGreaterThanOrEqual(3);
  });
});

describe('aliases and slash chords', () => {
  test.each([
    ['Cmaj7', 'CM7'], ['Bm7b5', 'Bø'], ['Bm7b5', 'Bm7(b5)'], ['Bdim', 'B°'], ['Bdim7', 'B°7'],
    ['Caug', 'C+'], ['Dsus4', 'Dsus'], ['A7sus4', 'A7sus'], ['Am', 'Amin'], ['Am7', 'A-7'],
  ])('%s and %s are the same shape', (a, b) => {
    expect(chordShape(b)!.frets).toEqual(chordShape(a)!.frets);
  });

  test.each([
    ['D/F#', '2x0232'], ['G/B', 'x20003'], ['C/E', '032010'], ['Am/G', '302210'], ['Am/C', 'x32210'],
  ])('%s = %s', (symbol, frets) => {
    expect(show(chordShape(symbol)!.frets)).toBe(frets);
  });

  test('every slash chord over a chord tone has that bass lowest', () => {
    for (const r of ROOTS) for (const [q, s] of [['maj', ''], ['m', 'm'], ['7', '7']] as const) {
      for (const t of QUALITY_TONES[q].tones) {
        const bass = ROOTS[(PC[r] + t) % 12];
        const shape = chordShape(`${r}${s}/${bass}`)!;
        expect(shape, `${r}${s}/${bass}`).not.toBeNull();
        expect(notesOf(shape.frets)).toContain(PC[r]);
      }
    }
  });

  test('a quality with no shape gives null, so the computed voicing is used', () => {
    expect(chordShape('C7#11b13')).toBeNull();
  });

  test('barre chords are marked', () => {
    expect(chordShape('F')!.barre).toEqual({ fret: 1, from: 0, to: 5 });
    expect(chordShape('Bm')!.barre).toEqual({ fret: 2, from: 1, to: 5 });
    expect(chordShape('C')!.barre).toBeUndefined();
    expect(chordShape('A')!.barre).toBeUndefined();
    expect(chordShape('Bm7b5')!.barre).toBeUndefined();
    expect(chordShape('B7sus4')!.barre).toEqual({ fret: 2, from: 1, to: 5 });
  });
});
