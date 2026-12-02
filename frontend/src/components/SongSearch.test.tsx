import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { SongSearch } from './SongSearch';
import * as api from '../api';

vi.mock('../api');

const song = (title: string) => ({
  source: 'ultimate_guitar', title, artist: 'x', url: `https://x/${title}`,
  rating: 0, rating_count: 0, has_bars: false, quality_score: 0,
});

beforeEach(() => vi.useFakeTimers());
afterEach(() => { vi.useRealTimers(); vi.resetAllMocks(); });

// Live bug (2026-12-02): typing "i me mine" searched "i me min" (the debounced
// search read the query from one keystroke earlier), so the Beatles song
// never came up.
test('the automatic search uses the full text that was typed', async () => {
  vi.mocked(api.searchSongs).mockResolvedValue({ query: '', total: 0, results: [] } as never);
  render(<SongSearch />);
  const input = screen.getByPlaceholderText(/search for songs/i);
  for (const v of ['i me m', 'i me mi', 'i me min', 'i me mine']) fireEvent.change(input, { target: { value: v } });
  await act(() => vi.advanceTimersByTimeAsync(600));
  expect(vi.mocked(api.searchSongs).mock.calls.map(c => c[0])).toEqual(['i me mine']);
});

test('an older search answering late does not replace the newer results', async () => {
  let answerOld!: (v: unknown) => void;
  vi.mocked(api.searchSongs)
    .mockImplementationOnce(() => new Promise(r => { answerOld = r; }) as never)
    .mockResolvedValueOnce({ query: 'i me mine', total: 1, results: [song('I Me Mine')] } as never);
  render(<SongSearch />);
  const input = screen.getByPlaceholderText(/search for songs/i);
  fireEvent.change(input, { target: { value: 'i me min' } });
  await act(() => vi.advanceTimersByTimeAsync(600));
  fireEvent.change(input, { target: { value: 'i me mine' } });
  await act(() => vi.advanceTimersByTimeAsync(600));
  await act(async () => answerOld({ query: 'i me min', total: 1, results: [song('End Of The Road')] }));
  expect(screen.queryByText('End Of The Road')).toBeNull();
  expect(screen.getByText('I Me Mine')).toBeTruthy();
});
