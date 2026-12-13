import { render, screen } from '@testing-library/react';
import { test, expect } from 'vitest';
import { SettingsProvider } from '../lib/settingsContext';
import { ColourKey } from './ColourKey';

const counts = { diatonic: 10, secondary_dominant: 1, borrowed: 2, diminished: 0, deceptive: 0, other: 3 };

test('the colour key explains every colour, the neutral non-diatonic one included', () => {
  render(<SettingsProvider><ColourKey counts={counts} active="other" /></SettingsProvider>);
  for (const id of ['diatonic', 'secondary_dominant', 'borrowed', 'diminished', 'deceptive', 'other']) {
    expect(screen.getByTestId(`colour-key-${id}`)).toBeTruthy();
  }
  const other = screen.getByTestId('colour-key-other');
  expect(other.textContent).toContain('Non-diatonic');
  expect(other.textContent).toContain('Outside the key');
  expect(other.textContent).toContain('3');
});

test('the meanings open on demand', async () => {
  const { fireEvent } = await import('@testing-library/react');
  render(<SettingsProvider><ColourKey counts={counts} /></SettingsProvider>);
  const btn = screen.getByRole('button', { name: 'What they mean' });
  expect(btn.getAttribute('aria-expanded')).toBe('false');
  fireEvent.click(btn);
  expect(screen.getByRole('button', { name: 'Hide meanings' }).getAttribute('aria-expanded')).toBe('true');
});

test('"Diatonic" says why E7 counts in A minor (harmonic minor), as the analysis does', () => {
  render(<SettingsProvider><ColourKey counts={counts} active="diatonic" /></SettingsProvider>);
  const diatonic = screen.getByTestId('colour-key-diatonic');
  expect(diatonic.textContent).toContain('E7 in A minor');
  expect(diatonic.textContent).toContain('harmonic minor');
});
