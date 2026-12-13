/**
 * A pasted tab as alphaTex, the text format alphaTab renders and plays
 * (https://alphatab.net/docs/alphatex/introduction).
 *
 * A text tab has the notes but not the rhythm. Guessing the rhythm from the
 * spacing was tried against 48,000 Guitar Pro songs and still sounded wrong
 * by ear (2026-12-13), so the notes play on a steady pulse instead: one
 * column per beat, each bar as long as its columns. It says "no rhythm"
 * rather than play a wrong one; a Guitar Pro file plays its real rhythm.
 */

import type { TabStaff } from '../types';

const MAX_BEATS = 16; // alphaTab refuses very long bars (40 beats fails), so a long one is split

/** A bar of one beat per column, its time signature fitted to them. */
function pulseBarTex(columns: string[]): string {
  if (columns.length === 0) return '\\ts (4 4) r.1';
  const bars: string[] = [];
  for (let i = 0; i < columns.length; i += MAX_BEATS) {
    const part = columns.slice(i, i + MAX_BEATS);
    bars.push(`\\ts (${part.length} 4) ${part.map(c => `${c}.4`).join(' ')}`);
  }
  return bars.join(' | ');
}

/** A length in 16ths as alphaTex durations, longest first (5 = a quarter and a 16th). */
function pieces(len: number): number[] {
  const out: number[] = [];
  for (const p of [16, 8, 4, 2, 1]) while (len >= p) { out.push(16 / p); len -= p; }
  return out;
}

const MAX_SIXTEENTHS = 32;

/** A bar played with the lengths someone tapped: each column then rests out its length. */
function tappedBarTex(columns: string[], lengths: number[]): string {
  if (columns.length === 0) return '\\ts (4 4) r.1';
  const bars: string[] = [];
  let beats: string[] = [];
  let total = 0;
  const flush = () => { if (beats.length) bars.push(`\\ts (${total} 16) ${beats.join(' ')}`); beats = []; total = 0; };
  columns.forEach((c, i) => {
    const len = lengths[i];
    if (total + len > MAX_SIXTEENTHS) flush();
    const [first, ...rest] = pieces(len);
    beats.push(`${c}.${first}`, ...rest.map(d => `r.${d}`));
    total += len;
  });
  flush();
  return bars.join(' | ');
}

/**
 * A 4/4 bar from a recording: `starts` gives each column's place in 16ths
 * from the bar line (0-15), so the notes keep the timing they were played
 * with; the gap before the first note rests, and each note lasts until the next.
 */
function gridBarTex(columns: string[], starts: number[]): string {
  if (columns.length === 0) return '\\ts (4 4) r.1';
  const beats: string[] = [];
  const at = starts.map(s => Math.min(15, Math.max(0, s)));
  if (at[0] > 0) beats.push(...pieces(at[0]).map(d => `r.${d}`));
  columns.forEach((c, i) => {
    const len = Math.max(1, (i + 1 < at.length ? at[i + 1] : 16) - at[i]);
    const [first, ...rest] = pieces(len);
    beats.push(`${c}.${first}`, ...rest.map(d => `r.${d}`));
  });
  return `\\ts (4 4) ${beats.join(' ')}`;
}

/**
 * Tap times (ms, one per column) as lengths in 16ths, and the tempo that keeps
 * them as tapped: the middle gap is a quarter note, every gap rounds to the
 * nearest 16th of it (1 to 16), and the last note lasts as long as the middle gap.
 */
export function tapRhythm(times: number[]): { lengths: number[]; bpm: number } {
  const gaps = times.slice(1).map((t, i) => t - times[i]).filter(g => g > 0);
  const sorted = [...gaps].sort((a, b) => a - b);
  const quarter = sorted.length ? sorted[Math.floor(sorted.length / 2)] : 500;
  const lengths = gaps.map(g => Math.min(16, Math.max(1, Math.round((g / quarter) * 4))));
  while (lengths.length < times.length) lengths.push(4);
  return { lengths, bpm: Math.min(300, Math.max(30, 60000 / quarter)) };
}

/** How many columns a tab has as written (repeats not counted): one tap each. */
export function columnCount(tabs: TabStaff[]): number {
  return tabs.reduce((n, staff) => n + staff.events.filter(ev => ev.bar < Math.max(staff.bars, 1) && columnTex(ev.frets)).length, 0);
}

function columnTex(frets: string[]): string | null {
  // "string:fret", string 1 = the top line: alphaTex writes fret.string, string 1 = the highest.
  const notes = frets
    .map(f => f.split(':'))
    .filter(([s, fr]) => /^\d+$/.test(s) && /^\d+$/.test(fr))
    .map(([s, fr]) => `${fr}.${s}`);
  if (notes.length === 0) return null;
  return notes.length === 1 ? notes[0] : `(${notes.join(' ')})`;
}

/** How a tab should be timed: tapped lengths in 16ths, one per column as written (see tapRhythm), or each
 *  column's 16th within its bar (a tab written from a recording, see audioNotes). Without either, one beat each. */
export type TabRhythm = { lengths: number[] } | { starts: number[] };

export function tabToAlphaTex(tabs: TabStaff[], bpm = 90, rhythm?: number[] | TabRhythm): string {
  const r: TabRhythm | undefined = Array.isArray(rhythm) ? { lengths: rhythm } : rhythm;
  let at = 0;
  const tuning = tabs[0]?.tuning ?? ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'];
  const bars: string[] = [];
  for (const staff of tabs) {
    const n = Math.max(staff.bars, 1);
    const byBar: string[][] = Array.from({ length: n }, () => []);
    for (const ev of staff.events) {
      const col = columnTex(ev.frets);
      if (col && ev.bar < byBar.length) byBar[ev.bar].push(col);
    }
    const staffBars = byBar.map(cols => {
      if (!r) return pulseBarTex(cols);
      const mine = ('lengths' in r ? r.lengths : r.starts).slice(at, at + cols.length);
      at += cols.length;
      return 'lengths' in r ? tappedBarTex(cols, mine) : gridBarTex(cols, mine);
    });
    for (let r = 0; r < Math.max(staff.repeat, 1); r++) bars.push(...staffBars);
  }
  return [
    `\\tempo ${Math.round(bpm)}`,
    '\\track "Guitar"',
    '\\staff {tabs}',
    `\\tuning (${tuning.join(' ')})`,
    bars.join(' | '),
  ].join('\n');
}
