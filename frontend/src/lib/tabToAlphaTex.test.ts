import { expect, test } from 'vitest';
import { columnCount, tabToAlphaTex, tapRhythm } from './tabToAlphaTex';
import type { TabStaff } from '../types';

const staff: TabStaff = {
  tuning: ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'], bars: 2, repeat: 1, chords: [],
  events: [
    { bar: 0, notes: [], frets: ['6:7', '5:9', '4:8', '3:8', '2:7'] },
    { bar: 0, notes: [], frets: ['1:5'] },
    { bar: 0, notes: [], frets: ['2:7'] },
  ],
};

test('a text tab plays one column per beat, each bar as long as its columns; an empty bar rests', () => {
  const tex = tabToAlphaTex([staff], 120);
  expect(tex).toContain('\\tempo 120');
  expect(tex).toContain('\\tuning (E4 B3 G3 D3 A2 E2)');
  expect(tex.split('\n').pop()).toBe('\\ts (3 4) (7.6 9.5 8.4 8.3 7.2).4 5.1.4 7.2.4 | \\ts (4 4) r.1');
});

test('a repeated staff is written out as many times as it is played', () => {
  const tex = tabToAlphaTex([{ ...staff, bars: 1, repeat: 2 }]);
  expect(tex.split('\n').pop()).toBe('\\ts (3 4) (7.6 9.5 8.4 8.3 7.2).4 5.1.4 7.2.4 | \\ts (3 4) (7.6 9.5 8.4 8.3 7.2).4 5.1.4 7.2.4');
});

test('spacing on the tab does not change the timing: it is not the rhythm', () => {
  const spaced: TabStaff = {
    tuning: ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'], bars: 1, repeat: 1, chords: [],
    events: [
      { bar: 0, position: 0, notes: [], frets: ['2:7'] },
      { bar: 0, position: 0.25, notes: [], frets: ['2:7'] },
      { bar: 0, position: 0.75, notes: [], frets: ['2:7'] },
    ],
  };
  expect(tabToAlphaTex([spaced]).split('\n').pop()).toBe('\\ts (3 4) 7.2.4 7.2.4 7.2.4');
});

test('a bar with more than 16 columns plays as bars of up to 16 beats', () => {
  const long: TabStaff = {
    tuning: ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'], bars: 1, repeat: 1, chords: [],
    events: Array.from({ length: 20 }, () => ({ bar: 0, notes: [], frets: ['1:0'] })),
  };
  const bars = tabToAlphaTex([long]).split('\n').pop()!.split(' | ');
  expect(bars.map(b => b.split(' ')[0] + ' ' + b.split(' ')[1])).toEqual(['\\ts (16', '\\ts (4']);
});

test('taps become lengths: the middle gap is a quarter, the rest round to 16ths, the tempo keeps them', () => {
  // quarter, quarter, eighth, eighth, half at 500 ms a quarter (120 bpm); last note gets a quarter
  const { lengths, bpm } = tapRhythm([0, 500, 1000, 1250, 1500, 2500]);
  expect(lengths).toEqual([4, 4, 2, 2, 8, 4]);
  expect(bpm).toBe(120);
});

test('a tab played with tapped lengths: each bar as long as its taps', () => {
  expect(columnCount([staff])).toBe(3);
  const tex = tabToAlphaTex([staff], 120, [4, 2, 6]);
  // 6 16ths = a quarter note then an eighth rest
  expect(tex.split('\n').pop()).toBe('\\ts (12 16) (7.6 9.5 8.4 8.3 7.2).4 5.1.8 7.2.4 r.8 | \\ts (4 4) r.1');
});

test('a tab from a recording keeps its timing in 4/4 bars: a rest before the first note, each note until the next', () => {
  // columns at 16ths 2, 4 and 10 of the bar
  const tex = tabToAlphaTex([staff], 100, { starts: [2, 4, 10] });
  expect(tex.split('\n')[0]).toBe('\\tempo 100');
  expect(tex.split('\n').pop()).toBe('\\ts (4 4) r.8 (7.6 9.5 8.4 8.3 7.2).8 5.1.4 r.8 7.2.4 r.8 | \\ts (4 4) r.1');
});
