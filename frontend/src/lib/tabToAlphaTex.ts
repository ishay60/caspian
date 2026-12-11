/**
 * A pasted tab as alphaTex, the text format alphaTab renders and plays
 * (https://alphatab.net/docs/alphatex/introduction).
 *
 * A text tab has the notes but almost never the rhythm, so this gives every
 * column of a bar an equal share of a 4/4 bar ("practice timing"): 1, 2, 4, 8
 * or 16 slots, the rest of the slots left as rests. It is a way to hear the
 * notes, not the song's real rhythm.
 */

import type { TabStaff } from '../types';

const SLOTS = [1, 2, 4, 8, 16];

function barTex(columns: string[]): string {
  if (columns.length === 0) return ':1 r';
  const slots = SLOTS.find(s => s >= columns.length) ?? 16;
  const beats = columns.slice(0, slots);
  while (beats.length < slots) beats.push('r');
  return `:${slots} ${beats.join(' ')}`;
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
    const byBar: string[][] = Array.from({ length: Math.max(staff.bars, 1) }, () => []);
    for (const ev of staff.events) {
      const col = columnTex(ev.frets);
      if (col && ev.bar < byBar.length) byBar[ev.bar].push(col);
    }
    const staffBars = byBar.map(barTex);
    for (let r = 0; r < Math.max(staff.repeat, 1); r++) bars.push(...staffBars);
  }
  return [
    `\\tempo ${Math.round(bpm)}`,
    '\\track "Guitar"',
    '\\staff {tabs}',
    `\\tuning (${tuning.join(' ')})`,
    '\\ts (4 4)',
    bars.join(' | '),
  ].join('\n');
}
