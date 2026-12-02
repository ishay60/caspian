import type { ChordLyricsLine } from '../types';

export const HEBREW = /[֐-׿]/;

/** A run of lyrics with the chord played at its start (null: no chord). */
export interface Segment { chord: string | null; text: string }

/**
 * Split a chord-over-lyrics line into segments in reading order, each chord
 * attached to the word it sits over.
 *
 * Columns come from the source page's chord row (LTR). For Hebrew lyrics,
 * Tab4u right-aligns both rows, so a column is measured from the right edge
 * of a row `width` wide, and lyrics index i sits at column width-1-i.
 * Anchors snap to the start of the word (a chord over a space goes to the
 * next word), so the layout works in any font and size.
 */
export function lineSegments(line: ChordLyricsLine): Segment[] {
  const { lyrics } = line;
  const chords = [...line.chords].sort((a, b) => a[0] - b[0]);
  if (!lyrics.trim()) return chords.map(([, chord]) => ({ chord, text: '' }));

  const rtl = HEBREW.test(lyrics);
  const width = Math.max(lyrics.length, ...chords.map(([col, sym]) => col + sym.length));
  const anchors = chords.map(([col, chord]) => {
    let i = rtl ? width - 1 - Math.round(col + (chord.length - 1) / 2) : col;
    i = Math.max(0, Math.min(i, lyrics.length));
    if (lyrics[i] === ' ') while (i < lyrics.length && lyrics[i] === ' ') i++;
    else if (i < lyrics.length) while (i > 0 && lyrics[i - 1] !== ' ') i--;
    return { i, chord };
  });
  // Reading order: by position in the lyrics, keeping the chord order on ties
  // (for RTL, chords sorted by column run right to left, i.e. reversed).
  if (rtl) anchors.reverse();
  anchors.sort((a, b) => a.i - b.i);

  const segments: Segment[] = [];
  if (anchors.length === 0 || anchors[0].i > 0) {
    segments.push({ chord: null, text: lyrics.slice(0, anchors[0]?.i ?? lyrics.length) });
  }
  anchors.forEach((a, k) => {
    segments.push({ chord: a.chord, text: lyrics.slice(a.i, anchors[k + 1]?.i ?? lyrics.length) });
  });
  return segments;
}
