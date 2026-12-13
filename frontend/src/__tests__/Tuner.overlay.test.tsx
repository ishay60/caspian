import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, expect, test, vi } from 'vitest';
import App from '../App';
import { Tuner } from '../components/Tuner';
import { SettingsProvider } from '../lib/settingsContext';

afterEach(() => vi.unstubAllGlobals());

// Live bug (2026-12-02): the tuner mounted under the landing page, off screen,
// so clicking "Tuner" looked like it did nothing. It must open over the page.
test('the Tuner button opens the tuner on top of the page, and Escape closes it', async () => {
  render(<App />);
  fireEvent.click(screen.getByRole('button', { name: /tuner/i }));
  const dialog = await screen.findByRole('dialog', { name: /tuner/i });
  expect(dialog.className).toMatch(/\bfixed\b/);
  expect(await screen.findByText(/start tuner/i)).toBeTruthy();
  fireEvent.keyDown(document, { key: 'Escape' });
  expect(screen.queryByRole('dialog', { name: /tuner/i })).toBeNull();
});

test('a blocked microphone is explained instead of silently doing nothing', async () => {
  vi.stubGlobal('navigator', { ...navigator, mediaDevices: { getUserMedia: () => Promise.reject(new DOMException('denied', 'NotAllowedError')) } });
  render(<SettingsProvider><Tuner /></SettingsProvider>);
  fireEvent.click(screen.getByText(/start tuner/i));
  expect((await screen.findByRole('alert')).textContent).toMatch(/microphone/i);
});

test('the tuner speaks Hebrew when the app is in Hebrew', () => {
  // Live audit (Dec 13 2026): the tuner was English-only in the Hebrew UI.
  localStorage.setItem('caspian-lang', JSON.stringify('he'));
  render(<SettingsProvider><Tuner /></SettingsProvider>);
  expect(screen.getByText('מכוון כרומטי')).toBeTruthy();
  expect(screen.getByRole('button', { name: /הפעל מכוון/ })).toBeTruthy();
  expect(screen.queryByText('Start Tuner')).toBeNull();
  localStorage.clear();
});
