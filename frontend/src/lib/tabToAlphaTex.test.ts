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
