import { expect, test } from 'vitest';
import { tabToAlphaTex } from './tabToAlphaTex';
import type { TabStaff } from '../types';

const staff: TabStaff = {
  tuning: ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'], bars: 2, repeat: 1, chords: [],
  events: [
    { bar: 0, notes: [], frets: ['6:7', '5:9', '4:8', '3:8', '2:7'] },
    { bar: 0, notes: [], frets: ['1:5'] },
    { bar: 0, notes: [], frets: ['2:7'] },
  ],
};

test('each bar shares a 4/4 bar evenly, empty slots and bars rest', () => {
  const tex = tabToAlphaTex([staff], 120);
  expect(tex).toContain('\\tempo 120');
  expect(tex).toContain('\\tuning (E4 B3 G3 D3 A2 E2)');
  expect(tex.split('\n').pop()).toBe(':4 (7.6 9.5 8.4 8.3 7.2) 5.1 7.2 r | :1 r');
});

test('a repeated staff is written out as many times as it is played', () => {
  const tex = tabToAlphaTex([{ ...staff, bars: 1, repeat: 2 }]);
  expect(tex.split('\n').pop()).toBe(':4 (7.6 9.5 8.4 8.3 7.2) 5.1 7.2 r | :4 (7.6 9.5 8.4 8.3 7.2) 5.1 7.2 r');
});

test('with positions from the spacing, each note starts at its place and lasts until the next', () => {
  // "|-7---7-------7-|": quarter, half, quarter.
  const spaced: TabStaff = {
    tuning: ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'], bars: 1, repeat: 1, chords: [],
    events: [
      { bar: 0, position: 0, notes: [], frets: ['2:7'] },
      { bar: 0, position: 0.25, notes: [], frets: ['2:7'] },
      { bar: 0, position: 0.75, notes: [], frets: ['2:7'] },
    ],
  };
  expect(tabToAlphaTex([spaced]).split('\n').pop()).toBe('7.2.4 7.2.2 7.2.4');
});

test('a late first note rests until it, and an odd gap is a note plus a rest', () => {
  const spaced: TabStaff = {
    tuning: ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'], bars: 1, repeat: 1, chords: [],
    events: [
      { bar: 0, position: 0.125, notes: [], frets: ['1:5'] },
      { bar: 0, position: 0.5, notes: [], frets: ['6:7', '5:9'] },
    ],
  };
  // starts on the 3rd 16th; 6 16ths = a quarter + an eighth rest; then a half.
  expect(tabToAlphaTex([spaced]).split('\n').pop()).toBe('r.8 5.1.4 r.8 (7.6 9.5).2');
});
