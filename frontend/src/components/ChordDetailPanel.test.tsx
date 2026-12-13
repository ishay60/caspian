import { fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, expect, test } from 'vitest';
import { ChordDetailPanel } from './ChordDetailPanel';
import { orderByChoice } from '../lib/borrowedChoice';
import { SettingsProvider } from '../lib/settingsContext';
import type { ChordAnalysis, Key } from '../types';

const key: Key = { root_name: 'A', root: 9, mode: 'natural_minor', scale_pitches: [9, 11, 0, 2, 4, 5, 7] };
const borrowed = (detail: string, confidence: number) => ({ type: 'borrowed', detail, confidence });

const d: ChordAnalysis = {
  symbol: 'D', root_name: 'D', root: 2, quality: 'major', bass_name: 'D', bass: 2, pitches: [2, 6, 9],
  is_inverted: false, roman_numeral: 'IV', is_diatonic: false,
  diatonic_in_scales: ['dorian', 'major', 'melodic_minor', 'mixolydian'],
  interpretations: [
    borrowed('Borrowed from A Dorian', 0.95),
    borrowed('Borrowed from A Major', 0.6),
    borrowed('Borrowed from A Melodic Minor', 0.5),
  ],
  bass_motion_from_previous: null, common_tones_with_previous: [], common_tones_with_next: [],
  deceptive_resolution: null, secondary_dominant: null,
} as ChordAnalysis;

beforeEach(() => localStorage.clear());
afterEach(() => localStorage.clear());

const details = () =>
  within(screen.getByRole('region', { name: /interpretations/i }))
    .getAllByText(/^Borrowed from/).map(el => el.textContent);

test('lists the analysis order, then lets the user pick another source', () => {
  render(<SettingsProvider><ChordDetailPanel chord={d} keyInfo={key} /></SettingsProvider>);
  expect(details()[0]).toBe('Borrowed from A Dorian');

  fireEvent.click(screen.getByRole('button', { name: /Borrowed from A Major/ }));
  expect(details()[0]).toBe('Borrowed from A Major');
  expect(screen.getByText('Your pick')).toBeTruthy();

  fireEvent.click(screen.getByRole('button', { name: 'Reset' }));
  expect(details()[0]).toBe('Borrowed from A Dorian');
});

test('orderByChoice keeps non-borrowed interpretations in place and ignores stale picks', () => {
  const other = { type: 'secondary_dominant', detail: 'V/V', confidence: 0.9 };
  const list = [other, borrowed('X', 0.95), borrowed('Y', 0.6)];
  expect(orderByChoice(list, 'Y').map(i => i.detail)).toEqual(['V/V', 'Y', 'X']);
  expect(orderByChoice(list, 'gone')).toBe(list);
  expect(orderByChoice(list, null)).toBe(list);
});

test('says why in plain words, follows the picked source, and offers the plain chord to compare', () => {
  render(<SettingsProvider><ChordDetailPanel chord={d} keyInfo={key} prevChord="Am" nextChord="Am" /></SettingsProvider>);
  const why = screen.getByTestId('chord-why');
  expect(why.textContent).toContain('D isn’t in A Natural Minor. It comes from A Dorian');
  expect(screen.getByTestId('hear-difference').textContent).toContain('D → Dm');
  fireEvent.click(screen.getByRole('button', { name: /Borrowed from A Major/ }));
  expect(screen.getByTestId('chord-why').textContent).toContain('It comes from A Major');
});
