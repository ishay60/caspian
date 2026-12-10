import { render, screen } from '@testing-library/react';
import { expect, test } from 'vitest';
import { SectionKeyLine, SectionTheoryDetails } from './SectionTheory';
import { SettingsProvider } from '../lib/settingsContext';
import type { ChordAnalysis, Key, Section } from '../types';

const key = (root_name: string, root: number): Key => ({ root_name, root, mode: 'major', scale_pitches: [] });
const chord = (symbol: string) => ({ symbol, interpretations: [] }) as unknown as ChordAnalysis;

// The chorus of "Life On Mars?": in Bb after a verse in F.
const chorus: Section = {
  name: 'Chorus',
  chords: ['Gm7', 'Gbaug', 'Bb/F', 'Ebm7', 'Bb'].map(chord),
  key: key('Bb', 10),
  key_change: {
    from_key: key('F', 5), to_key: key('Bb', 10), relation: 'subdominant',
    pivot_symbol: 'Gm7', pivot_from_numeral: 'ii7', pivot_to_numeral: 'vi7',
  },
  line_cliches: [{ notes: ['G', 'Gb', 'F'], direction: 'descending', start_position: 0, chord_symbols: ['Gm7', 'Gbaug', 'Bb/F'], held_tones: ['Bb', 'D'] }],
  cadences: [{ type: 'minor_plagal', detail: 'Ebm7 → Bb: iv–I', position: 4, numerals: 'iv–I' }],
};

test('says the section key, the key change and its pivot', () => {
  render(<SettingsProvider><SectionKeyLine section={chorus} songKeyRoot={5} songKeyMode="major" /></SettingsProvider>);
  const line = screen.getByTestId('section-key').textContent ?? '';
  expect(line).toContain('Key: Bb Major');
  expect(line).toContain('from F Major');
  expect(line).toContain('subdominant');
  expect(line).toContain('Gm7 (ii7 → vi7)');
});

test('says nothing when the section is in the song key', () => {
  const verse: Section = { name: 'Verse', chords: [], key: key('F', 5) };
  render(<SettingsProvider><SectionKeyLine section={verse} songKeyRoot={5} songKeyMode="major" /></SettingsProvider>);
  expect(screen.queryByTestId('section-key')).toBeNull();
});

test('lists line clichés and cadences', () => {
  render(<SettingsProvider><SectionTheoryDetails section={chorus} /></SettingsProvider>);
  expect(screen.getByText('G – Gb – F')).toBeTruthy();
  expect(screen.getByText('Minor plagal')).toBeTruthy();
  expect(screen.getByText(/Ebm7 → Bb/).textContent).toContain('(iv–I)');
});
