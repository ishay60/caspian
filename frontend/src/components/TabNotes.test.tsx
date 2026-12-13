import { render, screen, fireEvent } from '@testing-library/react';
import { test, expect, vi } from 'vitest';
import { SettingsProvider } from '../lib/settingsContext';
import { TabNotes } from './TabNotes';
import type { TabStaff } from '../types';

const staff: TabStaff = {
  tuning: ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'], bars: 2, repeat: 2, chords: ['Bmaj7', 'D7'],
  lines: ['e|--7--|', 'B|-----|'],
  events: [
    { bar: 0, notes: ['B2', 'F#3', 'A#3', 'D#4', 'F#4'], frets: [], chord: 'Bmaj7', melody: 'F#', degree: '5' },
    { bar: 1, notes: ['F#4'], frets: [], chord: null, melody: 'F#', degree: '1' },
  ],
};

test('shows the tab exactly as written and the repeat, not a list of notes', () => {
  render(<SettingsProvider><TabNotes tabs={[staff]} chordsFromTab /></SettingsProvider>);
  expect(screen.getByTestId('tab-staff').textContent).toBe('e|--7--|\nB|-----|');
  const box = screen.getByTestId('tab-notes').textContent ?? '';
  expect(box).toContain('×2');
  expect(box).not.toContain('Bmaj7');
});

test('no tabs, nothing shown', () => {
  const { container } = render(<SettingsProvider><TabNotes tabs={[]} /></SettingsProvider>);
  expect(container.textContent).toBe('');
});

test('one line says how the melody sits in each bar’s key', () => {
  const fit = { notes: 4, in_key: 3, chord_tones: 3, outside: ['Eb over D7 (bar 2, b9)'] };
  render(<SettingsProvider><TabNotes tabs={[{ ...staff, melody_fit: fit }]} /></SettingsProvider>);
  const line = screen.getByTestId('melody-fit').textContent ?? '';
  expect(line).toContain('3 of 4 notes in the key');
  expect(line).toContain('Eb over D7 (bar 2, b9)');
});

test('a staff can be edited as text and sent back for analysis', () => {
  const onEditStaff = vi.fn();
  render(<SettingsProvider><TabNotes tabs={[staff]} onEditStaff={onEditStaff} /></SettingsProvider>);
  fireEvent.click(screen.getByTestId('tab-edit'));
  const box = screen.getByRole('textbox') as HTMLTextAreaElement;
  expect(box.value).toBe('e|--7--|\nB|-----|');
  fireEvent.change(box, { target: { value: 'e|--5--|\nB|-----|' } });
  fireEvent.click(screen.getByTestId('tab-edit-apply'));
  expect(onEditStaff).toHaveBeenCalledWith(['e|--7--|', 'B|-----|'], 'e|--5--|\nB|-----|');
  expect(screen.queryByTestId('tab-staff-editor')).toBeNull();
});

test('no edit button where the song has no text to edit', () => {
  render(<SettingsProvider><TabNotes tabs={[staff]} /></SettingsProvider>);
  expect(screen.queryByTestId('tab-edit')).toBeNull();
});
