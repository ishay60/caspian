/**
 * A pasted tab as alphaTex, the text format alphaTab renders and plays
 * (https://alphatab.net/docs/alphatex/introduction).
 *
 * A text tab has the notes but almost never the rhythm. Its spacing is a rough
 * guide to which notes are long and which are short
 * (https://www.oocities.org/yesmusic/whatistab.htm), so each note starts where
 * its column sits in the bar (event.position, 0 to 1), on a 16th-note grid of
 * a 4/4 bar, and lasts until the next one. Without positions, or when the
 * spacing can't be fitted to the grid, the bar's columns share it evenly
 * ("practice timing"). Either way it is a way to hear the notes, not the
 * song's real rhythm.
 */

import type { TabStaff } from '../types';

const SLOTS = [1, 2, 4, 8, 16];
const GRID = 16; // 16th notes in a 4/4 bar

/** A length in 16ths as alphaTex durations, longest first (5 = a quarter and a 16th). */
function pieces(len: number): number[] {
  const out: number[] = [];
  for (const p of [16, 8, 4, 2, 1]) while (len >= p) { out.push(GRID / p); len -= p; }
  return out;
}

/** Where each column starts on the 16th grid, or null if they can't all fit in order. */
function gridSlots(positions: number[]): number[] | null {
  const slots: number[] = [];
  for (const pos of positions) {
    let slot = Math.min(GRID - 1, Math.max(0, Math.round(pos * GRID)));
    const prev = slots[slots.length - 1];
    if (prev !== undefined && slot <= prev) slot = prev + 1;
    if (slot >= GRID) return null;
    slots.push(slot);
  }
  return slots;
}

/** Each column at its place in the bar, lasting until the next one; the gaps rest. */
function spacedBarTex(columns: string[], positions: number[]): string | null {
  const slots = gridSlots(positions);
  if (!slots) return null;
  const beats: string[] = pieces(slots[0]).map(d => `r.${d}`);
  slots.forEach((slot, i) => {
    const [first, ...rest] = pieces((slots[i + 1] ?? GRID) - slot);
    beats.push(`${columns[i]}.${first}`, ...rest.map(d => `r.${d}`));
  });
  return beats.join(' ');
}

function evenBarTex(columns: string[]): string {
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
    const n = Math.max(staff.bars, 1);
    const byBar: string[][] = Array.from({ length: n }, () => []);
    const posByBar: number[][] = Array.from({ length: n }, () => []);
    for (const ev of staff.events) {
      const col = columnTex(ev.frets);
      if (col && ev.bar < byBar.length) {
        byBar[ev.bar].push(col);
        posByBar[ev.bar].push(ev.position ?? NaN);
      }
    }
    const staffBars = byBar.map((cols, b) => {
      const pos = posByBar[b];
      const spaced = cols.length > 0 && pos.every(Number.isFinite) && (cols.length === 1 || pos.some(p => p !== pos[0]));
      return (spaced && spacedBarTex(cols, pos)) || evenBarTex(cols);
    });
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
