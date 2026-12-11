import { render, screen } from '@testing-library/react';
import { test, expect } from 'vitest';
import { SettingsProvider } from '../lib/settingsContext';
import { TabNotes } from './TabNotes';
import type { TabStaff } from '../types';

const staff: TabStaff = {
  tuning: ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'], bars: 2, repeat: 2, chords: ['Bmaj7', 'D7'],
  events: [
    { bar: 0, notes: ['B2', 'F#3', 'A#3', 'D#4', 'F#4'], frets: [], chord: 'Bmaj7', melody: 'F#', degree: '5' },
    { bar: 1, notes: ['F#4'], frets: [], chord: null, melody: 'F#', degree: '1' },
  ],
};

test('shows chords from stacked notes, single notes with their degree, and the repeat', () => {
  render(<SettingsProvider><TabNotes tabs={[staff]} chordsFromTab /></SettingsProvider>);
  const box = screen.getByTestId('tab-notes').textContent ?? '';
  expect(box).toContain('Bmaj7');
  expect(box).toContain('×2');
  expect(box).toContain('F#1');
});

test('no tabs, nothing shown', () => {
  const { container } = render(<SettingsProvider><TabNotes tabs={[]} /></SettingsProvider>);
  expect(container.textContent).toBe('');
});
