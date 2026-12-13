import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, expect, test, vi } from 'vitest';
import { TeacherNotes } from './TeacherNotes';
import { SettingsProvider } from '../lib/settingsContext';
import type { ChordAnalysis, Key, Section } from '../types';

const key: Key = { root_name: 'C', root: 0, mode: 'major', scale_pitches: [] };
const chord = (symbol: string, extra: Partial<ChordAnalysis> = {}): ChordAnalysis => ({
  symbol, root_name: symbol[0], root: 0, quality: 'major', bass_name: symbol[0], bass: 0, pitches: [],
  is_inverted: false, roman_numeral: '', is_diatonic: true, diatonic_in_scales: [], interpretations: [],
  bass_motion_from_previous: null, common_tones_with_previous: [], common_tones_with_next: [],
  deceptive_resolution: null, secondary_dominant: null, ...extra,
});
const verse: Section = {
  name: 'Verse',
  chords: [chord('C'), chord('A7', { is_diatonic: false, interpretations: [{ type: 'secondary_dominant', detail: 'V7/ii', confidence: 0.9 }] }), chord('Dm')],
};

afterEach(() => localStorage.clear());

test('shows form, key and devices, links to Learn, and a place shows the chord', () => {
  const onShow = vi.fn();
  render(<SettingsProvider><TeacherNotes sections={[verse, verse]} songKey={key} modalColor="mixolydian" onShow={onShow} /></SettingsProvider>);
  expect(screen.getByTestId('tn-form').textContent).toContain('Verse ×2');
  expect(screen.getByTestId('tn-key').textContent).toContain('Mixolydian feel');
  const link = screen.getByRole('link', { name: 'Secondary dominant' });
  expect(link.getAttribute('href')).toBe('#learn-secondary_dominant');
  expect(screen.getByTestId('tn-secondary_dominant').textContent).toContain('2 times');
  const places = screen.getAllByTestId('tn-place');
  expect(places.map(p => p.textContent)).toEqual(['Verse 1', 'Verse 2']);
  fireEvent.click(places[1]);
  expect(onShow).toHaveBeenCalledWith(1, 1);
});

test('Hebrew', () => {
  localStorage.setItem('caspian-lang', JSON.stringify('he'));
  render(<SettingsProvider><TeacherNotes sections={[{ ...verse, name: 'בית' }]} songKey={key} onShow={() => {}} /></SettingsProvider>);
  expect(screen.getByText('הערות למורה')).toBeTruthy();
  expect(screen.getByRole('link', { name: 'דומיננטה משנית' }).getAttribute('href')).toBe('#learn-secondary_dominant');
});

// Live check (13 Dec 2026): untitled Tab4u sections read "(B) · (C)"; "Middle 8 2".
test('untitled sections are Part n; a name ending in a number is told apart in brackets', () => {
  const sd = verse.chords[1];
  const untitled: Section = { name: '', chords: [chord('C'), sd] };
  const m8: Section = { name: 'Middle 8', chords: [chord('F'), sd] };
  render(<SettingsProvider><TeacherNotes sections={[untitled, m8, { ...m8 }]} songKey={key} onShow={() => {}} /></SettingsProvider>);
  expect(screen.getByTestId('tn-form').textContent).toContain('Part 1');
  expect(screen.getAllByTestId('tn-place').map(p => p.textContent)).toEqual(['Part 1', 'Middle 8 (1)', 'Middle 8 (2)']);
});

test('untitled sections are numbered among themselves', () => {
  const sd = verse.chords[1];
  const named: Section = { name: 'Chorus', chords: [chord('G'), sd] };
  const u = (x: string): Section => ({ name: '', chords: [chord(x), sd] });
  render(<SettingsProvider><TeacherNotes sections={[named, u('C'), named, u('D')]} songKey={key} onShow={() => {}} /></SettingsProvider>);
  const form = screen.getByTestId('tn-form').textContent ?? '';
  expect(form).toContain('Part 1');
  expect(form).toContain('Part 2');
  expect(form).not.toContain('Part 4');
});

// Live check (13 Dec 2026), אין לי ארץ אחרת on Tab4u: a lyrics-only untitled block made the parts read 1, 2, 4, 5.
test('untitled sections without chords, or with reader-made names, do not leave gaps', () => {
  const sd = verse.chords[1];
  const u = (x: string, name = ''): Section => ({ name, chords: [chord(x), sd] });
  const lyricsOnly: Section = { name: '', chords: [] };
  render(<SettingsProvider><TeacherNotes sections={[u('C'), lyricsOnly, u('D'), u('E', 'section_7')]} songKey={key} onShow={() => {}} /></SettingsProvider>);
  const form = screen.getByTestId('tn-form').textContent ?? '';
  expect(form).toContain('Part 2');
  expect(form).toContain('Part 3');
  expect(form).not.toContain('Part 4');
  expect(form).not.toContain('Part 7');
});
