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

function columnTex(frets: string[]): string | null {
  // "string:fret", string 1 = the top line: alphaTex writes fret.string, string 1 = the highest.
  const notes = frets
    .map(f => f.split(':'))
    .filter(([s, fr]) => /^\d+$/.test(s) && /^\d+$/.test(fr))
    .map(([s, fr]) => `${fr}.${s}`);
  if (notes.length === 0) return null;
  return notes.length === 1 ? notes[0] : `(${notes.join(' ')})`;
}

export function tabToAlphaTex(tabs: TabStaff[], bpm = 90): string {
  const tuning = tabs[0]?.tuning ?? ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'];
  const bars: string[] = [];
  for (const staff of tabs) {
    const n = Math.max(staff.bars, 1);
    const byBar: string[][] = Array.from({ length: n }, () => []);
    for (const ev of staff.events) {
      const col = columnTex(ev.frets);
      if (col && ev.bar < byBar.length) byBar[ev.bar].push(col);
    }
    const staffBars = byBar.map(pulseBarTex);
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
