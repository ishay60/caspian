import { expect, test } from 'vitest';
import { lineSegments } from './leadSheet';

const read = (segs: ReturnType<typeof lineSegments>) => segs.map(s => [s.chord, s.text.trim()]);

// Real Tab4u lines from לקחת את ידי בידך. On Tab4u the chord row (LTR) and the
// Hebrew lyrics (RTL) are both right-aligned; the playing order is Dm Gm and
// Bb C Dm A4. The old view laid both out left to right, so after the lyrics
// were trimmed the chords sat over the wrong words.
test('Hebrew: each chord lands on the word under it, in reading order', () => {
  expect(read(lineSegments({ chords: [[4, 'Gm'], [19, 'Dm']], lyrics: 'לקחת את ידי בידך ואמרת לי' }))).toEqual([
    [null, 'לקחת'], ['Dm', 'את ידי בידך'], ['Gm', 'ואמרת לי'],
  ]);
  expect(read(lineSegments({ chords: [[0, 'A4'], [4, 'Dm'], [12, 'C'], [17, 'Bb']], lyrics: 'בואי נרד אל הגן' }))).toEqual([
    ['Bb', 'בואי'], ['C', 'נרד אל'], ['Dm', 'הגן'], ['A4', ''],
  ]);
});

test('English: chords land on the word under them, left to right', () => {
  expect(read(lineSegments({ chords: [[0, 'C'], [11, 'G']], lyrics: 'When I find myself in times' }))).toEqual([
    ['C', 'When I find'], ['G', 'myself in times'],
  ]);
});

test('a chord-only line keeps its chords in order', () => {
  expect(read(lineSegments({ chords: [[0, 'Am'], [4, 'D']], lyrics: '' }))).toEqual([['Am', ''], ['D', '']]);
});

test('two chords on one word both stay, in order', () => {
  expect(read(lineSegments({ chords: [[0, 'C'], [2, 'G']], lyrics: 'Yesterday' }))).toEqual([['C', ''], ['G', 'Yesterday']]);
});
