// Accessibility pass (13 Dec 2026). An axe-core scan of the app (English and Hebrew,
// phone and desktop) and a keyboard-only walk found these; each test pins one fix.
import { fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, expect, test, vi } from 'vitest';
import { SettingsProvider } from '../lib/settingsContext';
import { AuthProvider } from '../lib/authContext';
import { ChordBadge } from './ChordBadge';
import { ColourKey } from './ColourKey';
import { SongLibrary } from './SongLibrary';
import { AuthModal } from './AuthModal';
import { FormatBadge } from './FormatBadge';
import type { ChordAnalysis } from '../types';

beforeEach(() => localStorage.clear());

const chord = {
  symbol: 'Am', root_name: 'A', root: 9, quality: 'minor', bass_name: 'A', bass: 9, pitches: [],
  is_inverted: false, roman_numeral: 'vi', is_diatonic: true, diatonic_in_scales: [], interpretations: [],
  bass_motion_from_previous: null, common_tones_with_previous: [], common_tones_with_next: [],
  deceptive_resolution: null, secondary_dominant: null,
} as unknown as ChordAnalysis;

// axe "label-content-name-mismatch": the name was "Am, vi, Diatonic", which does not
// contain the visible "Am vi", so voice control ("click Am vi") could not find it.
test('a chord badge is named by what it shows, then its function', () => {
  render(<SettingsProvider><ChordBadge chord={chord} selected={false} onClick={() => {}} /></SettingsProvider>);
  const name = screen.getByRole('button').textContent!.replace(/\s+/g, ' ');
  expect(name).toMatch(/^Am ?vi/);
  expect(name).toContain('Diatonic');
});

// axe "definition-list" / "dlitem": the colour key was a <dl> with <div><div> rows.
test('the colour key is a list, one item per colour', () => {
  const counts = { diatonic: 3, secondary_dominant: 0, borrowed: 0, diminished: 0, deceptive: 0, other: 0 };
  const { container } = render(<SettingsProvider><ColourKey counts={counts} /></SettingsProvider>);
  expect(container.querySelector('dl, dt, dd')).toBeNull();
  expect(screen.getAllByRole('listitem')).toHaveLength(6);
});

// Unused colours were faded to half opacity, text included: 2.1:1 contrast.
test('an unused colour keeps readable text; only its swatch fades', () => {
  const counts = { diatonic: 3, secondary_dominant: 0, borrowed: 0, diminished: 0, deceptive: 0, other: 0 };
  render(<SettingsProvider><ColourKey counts={counts} /></SettingsProvider>);
  const row = screen.getByTestId('colour-key-deceptive');
  expect(row.style.opacity).toBe('');
  expect(row.querySelector('strong')!.style.color).toBe('var(--color-text-secondary)');
});

// Keyboard walk: Escape did nothing in the library panel.
test('Escape closes the library and puts focus back on its button', () => {
  render(<SettingsProvider><SongLibrary onLoadSong={vi.fn()} /></SettingsProvider>);
  const toggle = screen.getByRole('button', { name: 'Library' });
  fireEvent.click(toggle);
  expect(toggle.getAttribute('aria-expanded')).toBe('true');
  fireEvent.keyDown(document, { key: 'Escape' });
  expect(toggle.getAttribute('aria-expanded')).toBe('false');
  expect(document.activeElement).toBe(toggle);
});

test('a press outside closes the library', () => {
  render(<SettingsProvider><p>outside</p><SongLibrary onLoadSong={vi.fn()} /></SettingsProvider>);
  const toggle = screen.getByRole('button', { name: 'Library' });
  fireEvent.click(toggle);
  fireEvent.pointerDown(screen.getByText('outside'));
  expect(toggle.getAttribute('aria-expanded')).toBe('false');
});

// Keyboard walk: the sign-in window left focus behind it, and Tab walked out of it.
test('the sign-in window takes focus, keeps Tab inside, and has a name', () => {
  const opener = document.createElement('button');
  document.body.appendChild(opener);
  opener.focus();
  const { unmount } = render(<AuthProvider><SettingsProvider><AuthModal isOpen onClose={() => {}} /></SettingsProvider></AuthProvider>);
  const dialog = screen.getByRole('dialog', { name: 'Sign in' });
  expect(dialog.contains(document.activeElement)).toBe(true);
  const items = dialog.querySelectorAll<HTMLElement>('button:not([disabled]), input');
  items[items.length - 1].focus();
  fireEvent.keyDown(document, { key: 'Tab' });
  expect(document.activeElement).toBe(items[0]);
  unmount();
  expect(document.activeElement).toBe(opener);
  opener.remove();
});

// The format button was English only and its label hid the visible text.
test('the format button speaks Hebrew on the Hebrew site and is named by its text', () => {
  localStorage.setItem('caspian-lang', JSON.stringify('he'));
  render(<SettingsProvider><FormatBadge format="format_a" confidence="medium" isManual={false} /></SettingsProvider>);
  const btn = screen.getByRole('button');
  expect(btn.getAttribute('aria-label')).toBeNull();
  expect(btn.textContent).toContain('זוהה');
  expect(btn.textContent).toContain('סביר');
});
