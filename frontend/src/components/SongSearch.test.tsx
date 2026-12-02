import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { SongSearch } from './SongSearch';
import * as api from '../api';

vi.mock('../api');

const song = (title: string, source = 'ultimate_guitar') => ({
  source, title, artist: 'x', url: `https://x/${source}/${title}`,
  rating: 0, rating_count: 0, has_bars: false, quality_score: 0,
});
const answer = (results: ReturnType<typeof song>[]) => ({ query: '', total: results.length, results }) as never;

beforeEach(() => vi.useFakeTimers());
afterEach(() => { vi.useRealTimers(); vi.resetAllMocks(); });

const typeQuery = (v: string) => fireEvent.change(screen.getByPlaceholderText(/search for songs/i), { target: { value: v } });
const debounce = () => act(() => vi.advanceTimersByTimeAsync(600));

// Live bug (2026-12-02): typing "i me mine" searched "i me min" (the debounced
// search read the query from one keystroke earlier), so the Beatles song
// never came up.
test('the automatic search uses the full text that was typed', async () => {
  vi.mocked(api.searchSongs).mockResolvedValue(answer([]));
  render(<SongSearch />);
  for (const v of ['i me m', 'i me mi', 'i me min', 'i me mine']) typeQuery(v);
  await debounce();
  expect(new Set(vi.mocked(api.searchSongs).mock.calls.map(c => c[0]))).toEqual(new Set(['i me mine']));
});

test('an older search answering late does not replace the newer results', async () => {
  const late: ((v: unknown) => void)[] = [];
  vi.mocked(api.searchSongs).mockImplementation((q, source) =>
    q === 'i me min' ? new Promise(r => { late.push(r); }) as never : Promise.resolve(answer(source === 'ug' ? [song('I Me Mine')] : [])));
  render(<SongSearch />);
  typeQuery('i me min');
  await debounce();
  typeQuery('i me mine');
  await debounce();
  await act(async () => late.forEach(r => r(answer([song('End Of The Road')]))));
  expect(screen.queryByText('End Of The Road')).toBeNull();
  expect(screen.getByText('I Me Mine')).toBeTruthy();
});

// Live (2026-12-02): "all sources" waited ~15s for Tab4u before showing anything.
test('results from a fast source show while the slow source is still searching', async () => {
  vi.mocked(api.searchSongs).mockImplementation((_q, source) =>
    source === 'ug' ? Promise.resolve(answer([song('I Me Mine')])) : new Promise(() => {}) as never);
  render(<SongSearch />);
  typeQuery('i me mine');
  await debounce();
  expect(screen.getByText('I Me Mine')).toBeTruthy();
  expect(screen.getByText(/still searching tab4u/i)).toBeTruthy();
});

// Live (2026-12-02): "No results found" showed while typing, before any search ran.
test('"no results" only appears after every source has answered with nothing', async () => {
  let finishTab4u!: (v: unknown) => void;
  vi.mocked(api.searchSongs).mockImplementation((_q, source) =>
    source === 'ug' ? Promise.resolve(answer([])) : new Promise(r => { finishTab4u = r; }) as never);
  render(<SongSearch />);
  typeQuery('zzzz');
  expect(screen.queryByText(/no results/i)).toBeNull();
  await debounce();
  expect(screen.queryByText(/no results/i)).toBeNull();
  await act(async () => finishTab4u(answer([])));
  expect(screen.getByText(/no results/i)).toBeTruthy();
});

test('one source failing shows the other source and a plain note, not raw server text', async () => {
  vi.mocked(api.searchSongs).mockImplementation((_q, source) =>
    source === 'ug' ? Promise.reject(new Error('Search failed: {"detail":"Internal Server Error"}')) : Promise.resolve(answer([song('יום שישי', 'tab4u')])));
  render(<SongSearch />);
  typeQuery('יום שישי');
  await debounce();
  expect(screen.getByText('יום שישי')).toBeTruthy();
  expect(screen.getByText(/ultimate guitar didn't answer/i)).toBeTruthy();
  expect(screen.queryByText(/internal server error/i)).toBeNull();
});

test('pressing Enter searches once, not again when the typing pause ends', async () => {
  vi.mocked(api.searchSongs).mockResolvedValue(answer([]));
  render(<SongSearch />);
  typeQuery('let it be');
  fireEvent.keyDown(screen.getByPlaceholderText(/search for songs/i), { key: 'Enter' });
  await debounce();
  expect(vi.mocked(api.searchSongs).mock.calls.filter(c => c[1] === 'ug')).toHaveLength(1);
});

test('changing the source searches again', async () => {
  vi.mocked(api.searchSongs).mockResolvedValue(answer([]));
  render(<SongSearch />);
  typeQuery('let it be');
  await debounce();
  vi.mocked(api.searchSongs).mockClear();
  fireEvent.change(screen.getByRole('combobox'), { target: { value: 'tab4u' } });
  await debounce();
  expect(vi.mocked(api.searchSongs).mock.calls).toEqual([['let it be', 'tab4u']]);
});
