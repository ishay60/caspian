import { render, screen } from '@testing-library/react';
import { expect, test } from 'vitest';
import { InterpretationPanel } from './InterpretationPanel';
import { SettingsProvider } from '../lib/settingsContext';
import type { ChordAnalysis } from '../types';

// Live audit (Dec 13 2026): the chord panel showed the raw type name
// "tritone_substitution" for F#7b5 in "The Girl from Ipanema".
const chord = (type: string) => ({
  symbol: 'F#7b5', root_name: 'F#', root: 6, quality: 'dominant7', bass_name: 'F#', bass: 6, pitches: [6, 10, 0, 4],
  is_inverted: false, roman_numeral: 'bII7', is_diatonic: false, diatonic_in_scales: [],
  interpretations: [{ type, detail: 'detail text', confidence: 0.85 }],
  bass_motion_from_previous: null, common_tones_with_previous: [], common_tones_with_next: [],
  deceptive_resolution: null, secondary_dominant: null,
}) as ChordAnalysis;

test.each([
  ['tritone_substitution', 'Tritone substitute'],
  ['backdoor_dominant', 'Backdoor dominant'],
  ['dominant', 'Dominant'],
  ['chromatic_mediant', 'Chromatic mediant'],
])('names %s in words', (type, label) => {
  render(<SettingsProvider><InterpretationPanel chord={chord(type)} /></SettingsProvider>);
  expect(screen.getByText(label)).toBeTruthy();
  expect(screen.queryByText(type)).toBeNull();
});
