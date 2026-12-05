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

// Life On Mars (2026-12-03): the user wanted UG's ver 7, not the one Caspian ranked first.
const lifeOnMars = () => ({
  ...song('Life On Mars'), artist: 'David Bowie', url: 'https://ug/7', version: 7, rating: 4.8, rating_count: 1484,
  versions: [
    { ...song('Life On Mars'), artist: 'David Bowie', url: 'https://ug/1', version: 1, rating: 4.7, rating_count: 1032 },
    { ...song('Life On Mars'), artist: 'David Bowie', url: 'https://ug/10', version: 10, rating: 4.9, rating_count: 250 },
  ],
});

test('other versions of a song can be opened, and the pick comes first next time', async () => {
  localStorage.clear();
  vi.mocked(api.searchSongs).mockImplementation((_q, source) =>
    Promise.resolve(answer(source === 'ug' ? [lifeOnMars()] as never : [])));
  vi.mocked(api.fetchSheet).mockResolvedValue({ title: 'Life On Mars', artist: 'David Bowie', key: null } as never);
  const onSongSelected = vi.fn();
  const { unmount } = render(<SongSearch onSongSelected={onSongSelected} />);
  typeQuery('life on mars');
  await debounce();
  fireEvent.click(screen.getByText('2 other versions'));
  await act(async () => { fireEvent.click(screen.getByText('Version 10')); });
  expect(api.fetchSheet).toHaveBeenCalledWith('https://ug/10');
  expect(onSongSelected).toHaveBeenCalledWith(expect.anything(), 'https://ug/10');
  unmount();

  render(<SongSearch />);
  typeQuery('life on mars');
  await debounce();
  expect(screen.getByText('Your version')).toBeTruthy();
  expect(screen.getByText(/· Version 10/)).toBeTruthy();
  fireEvent.click(screen.getByText('2 other versions'));
  expect(screen.getByText('Version 7')).toBeTruthy();
  localStorage.clear();
});

test('a pasted chord sheet link opens that sheet instead of searching', async () => {
  localStorage.clear();
  vi.mocked(api.fetchSheet).mockResolvedValue({ title: 'Life On Mars', artist: 'David Bowie', key: null } as never);
  const onSongSelected = vi.fn();
  render(<SongSearch onSongSelected={onSongSelected} />);
  const url = 'https://tabs.ultimate-guitar.com/tab/david-bowie/life-on-mars-chords-1237810';
  typeQuery(url);
  await debounce();
  expect(api.searchSongs).not.toHaveBeenCalled();
  await act(async () => { fireEvent.click(screen.getByText('Open')); });
  expect(api.fetchSheet).toHaveBeenCalledWith(url);
  expect(onSongSelected).toHaveBeenCalledWith(expect.anything(), url);
  expect(localStorage.getItem('caspian-sheet-choice')).toContain(url);
  localStorage.clear();
});
