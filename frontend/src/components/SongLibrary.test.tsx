import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { SongLibrary } from './SongLibrary';
import { SettingsProvider } from '../lib/settingsContext';
import * as api from '../api';

vi.mock('../api', async (orig) => ({
  ...(await orig<typeof import('../api')>()),
  listCloudSongs: vi.fn(), createCloudSong: vi.fn(), updateCloudSong: vi.fn(),
  deleteCloudSong: vi.fn(), touchCloudSong: vi.fn(),
}));

beforeEach(() => localStorage.clear());
afterEach(() => vi.resetAllMocks());

const lib = (props: Partial<Parameters<typeof SongLibrary>[0]> = {}) =>
  render(<SettingsProvider><SongLibrary onLoadSong={vi.fn()} {...props} /></SettingsProvider>);

// Live bug (2026-12-02): signed-out visitors all used one shared cloud library.
test('signed out, the library lives in this browser and never calls the cloud', async () => {
  lib({ currentTitle: 'Let It Be', currentArtist: 'The Beatles', currentInputText: 'C G Am F' });
  fireEvent.click(screen.getByRole('button', { name: /library/i }));
  fireEvent.click(await screen.findByRole('button', { name: /save/i }));
  expect(await screen.findByText('Let It Be')).toBeTruthy();
  expect(api.listCloudSongs).not.toHaveBeenCalled();
  expect(api.createCloudSong).not.toHaveBeenCalled();
});

// Live bug (2026-12-02): a song opened from search had no Save button (no pasted text).
test('a song opened from search can be saved and opens again from its source', async () => {
  const onLoadSong = vi.fn();
  lib({ onLoadSong, currentTitle: 'America', currentArtist: 'Simon & Garfunkel', currentSourceUrl: 'https://tabs.ultimate-guitar.com/tab/x' });
  fireEvent.click(screen.getByRole('button', { name: /library/i }));
  fireEvent.click(await screen.findByRole('button', { name: /save/i }));
  fireEvent.click(await screen.findByText('America'));
  expect(onLoadSong).toHaveBeenCalledWith(expect.objectContaining({ sourceUrl: 'https://tabs.ultimate-guitar.com/tab/x' }));
});

test('saving the same song twice keeps one copy', async () => {
  lib({ currentTitle: 'Let It Be', currentArtist: 'The Beatles', currentInputText: 'C G Am F' });
  fireEvent.click(screen.getByRole('button', { name: /library/i }));
  fireEvent.click(await screen.findByRole('button', { name: /save/i }));
  fireEvent.click(await screen.findByRole('button', { name: /save/i }));
  await screen.findByText('Let It Be');
  expect(screen.getAllByText('Let It Be')).toHaveLength(1);
});

// Live bug (2026-12-13): the Hebrew library said "12m ago" in English.
test('saved times follow the app language', async () => {
  const { timeAgo } = await import('./SongLibrary');
  const now = Date.UTC(2026, 11, 13, 18, 0);
  expect(timeAgo(now - 12 * 60_000, 'en', now)).toBe('12 min. ago');
  expect(timeAgo(now - 12 * 60_000, 'he', now)).toMatch(/^לפני 12 /);
  expect(timeAgo(now - 3 * 3600_000, 'he', now)).toMatch(/^לפני 3 /);
});
