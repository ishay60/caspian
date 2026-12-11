import { render, screen } from '@testing-library/react';
import { test, expect } from 'vitest';
import { SettingsProvider } from '../lib/settingsContext';
import { SectionKeyAreas } from './KeyCycle';
import { circlePosition } from '../lib/circleOfFifths';
import { ChordBadge } from './ChordBadge';
import type { ChordAnalysis, Key, Section } from '../types';

const key = (root_name: string, root: number): Key => ({ root_name, root, mode: 'major', scale_pitches: [] });

const giantSteps: Section = {
  name: 'chorus',
  chords: [],
  key_areas: [
    { key: key('B', 11), start: 0, end: 0, approach: 'none' },
    { key: key('G', 7), start: 1, end: 2, arrival: 2, approach: 'V7–I' },
    { key: key('Eb', 3), start: 3, end: 4, arrival: 4, approach: 'V7–I' },
  ],
  key_cycle: { interval: 'major_third', keys: ['B', 'G', 'Eb'], moves: ['down', 'down'], start_root: 11, detail: '' },
};

test('circle of fifths positions', () => {
  expect(circlePosition(0)).toBe(0);  // C
  expect(circlePosition(7)).toBe(1);  // G
  expect(circlePosition(5)).toBe(11); // F
});

test('a major-third cycle lists its keys and draws the triangle', () => {
  render(<SettingsProvider><SectionKeyAreas section={giantSteps} /></SettingsProvider>);
  expect(screen.getByTestId('key-areas').textContent).toContain('B → G → Eb');
  expect(screen.getByTestId('key-triangle')).toBeTruthy();
});

test('a section in one key shows nothing', () => {
  const { container } = render(<SettingsProvider><SectionKeyAreas section={{ name: 'v', chords: [] }} /></SettingsProvider>);
  expect(container.textContent).toBe('');
});

test('a chord in another key is numbered in that key', () => {
  const d7 = {
    symbol: 'D7', root_name: 'D', root: 2, quality: 'dominant7', bass_name: 'D', bass: 2, pitches: [],
    is_inverted: false, roman_numeral: 'bIII7', is_diatonic: false, diatonic_in_scales: [], interpretations: [],
    bass_motion_from_previous: null, common_tones_with_previous: [], common_tones_with_next: [],
    deceptive_resolution: null, secondary_dominant: null, harmonic_function: 'dominant',
    local_key: key('G', 7), local_numeral: 'V7',
  } as ChordAnalysis;
  render(<SettingsProvider><ChordBadge chord={d7} selected={false} onClick={() => {}} /></SettingsProvider>);
  expect(screen.getByRole('button').textContent).toContain('V7/G');
});
