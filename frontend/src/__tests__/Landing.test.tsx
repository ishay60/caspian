import { render, screen } from '@testing-library/react';
import { expect, test } from 'vitest';
import App from '../App';

// 2026-12-02: search is the way in now; the landing shouldn't lead with a sample song.
test('the landing opens on song search, first in the tabs, with no sample song', () => {
  render(<App />);
  const tabs = screen.getAllByRole('tab');
  expect(tabs[0].textContent).toMatch(/search/i);
  expect(tabs[0].getAttribute('aria-selected')).toBe('true');
  expect(screen.getByPlaceholderText(/search for songs/i)).toBeTruthy();
  expect(screen.queryByText(/יום שישי חזר/)).toBeNull();
  expect(screen.getByRole('heading', { level: 1 }).textContent).toMatch(/find/i);
});
