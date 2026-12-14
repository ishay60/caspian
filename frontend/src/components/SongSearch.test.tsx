import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { SongSearch } from './SongSearch';
import * as api from '../api';
import { SettingsProvider } from '../lib/settingsContext';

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

// 2026-12-13: a searched song never came with its tab (Free Bird solo), because
// only chord pages were listed. A song's tab pages are now offered on its card.
test("a song's tab pages are offered on its card, and opening one keeps the chord-sheet pick", async () => {
  localStorage.clear();
  const tab = (part: string, version: number) => ({
    ...song('Night Heron'), kind: 'tab', part, version, url: `https://ug/tab-${part || 'whole'}-${version}`,
  });
  const card = { ...song('Night Heron'), kind: 'chords', version: 3, url: 'https://ug/chords-3',
    tabs: [tab('solo', 2), tab('', 7), tab('intro', 1), tab('', 4)] };
  vi.mocked(api.searchSongs).mockImplementation((_q, source) =>
    Promise.resolve(answer(source === 'ug' ? [card as never] : [])));
  vi.mocked(api.fetchSheet).mockResolvedValue({ title: 'Night Heron', artist: 'x', key: null } as never);
  const onSongSelected = vi.fn();
  render(<SongSearch onSongSelected={onSongSelected} />);
  typeQuery('night heron solo');
  await debounce();
  expect(screen.getByText('With tab')).toBeTruthy();
  expect(screen.getAllByTestId('tab-version').map(b => b.textContent)).toEqual(
    [expect.stringContaining('Solo · ver 2'), expect.stringContaining('Whole song · ver 7'), expect.stringContaining('Intro · ver 1')]);
  expect(screen.queryByTestId('no-tab-note')).toBeNull();
  fireEvent.click(screen.getByText('1 more tab'));
  expect(screen.getAllByTestId('tab-version')).toHaveLength(4);
  await act(async () => { fireEvent.click(screen.getByText('Solo · ver 2')); });
  expect(api.fetchSheet).toHaveBeenCalledWith('https://ug/tab-solo-2');
  expect(localStorage.getItem('caspian-sheet-choice') ?? '').not.toContain('tab-solo-2');
  localStorage.clear();
});

test('a search with no tab anywhere says so', async () => {
  vi.mocked(api.searchSongs).mockResolvedValue(answer([song('Slow Tide')]));
  render(<SongSearch />);
  typeQuery('slow tide');
  await debounce();
  expect(screen.getByTestId('no-tab-note').textContent).toMatch(/no tab page/i);
});

// Roadmap card "open Guitar Pro tabs from search": a song with Guitar Pro files only
// on UG lists them as links to UG, with how to open the downloaded file here.
test("a song's Guitar Pro files are linked on its card, not opened", async () => {
  const gp = (n: number) => ({ ...song('Master Of Puppets'), kind: 'gp', version: 1, url: `https://ug/gp-${n}` });
  const card = { ...song('Master Of Puppets'), match: 2, gp_files: [gp(1), gp(2)] };
  vi.mocked(api.searchSongs).mockImplementation((_q, source) =>
    Promise.resolve(answer(source === 'ug' ? [card as never] : [])));
  vi.mocked(api.fetchSheet).mockClear();
  render(<SongSearch />);
  typeQuery('master of puppets');
  await debounce();
  const links = screen.getAllByTestId('gp-file') as HTMLAnchorElement[];
  expect(links.map(a => a.getAttribute('href'))).toEqual(['https://ug/gp-1', 'https://ug/gp-2']);
  expect(links[0].target).toBe('_blank');
  expect(links[0].rel).toContain('noopener');
  expect(links[0].textContent).toMatch(/Guitar Pro file 1/);
  expect(screen.getByTestId('gp-files').textContent).toMatch(/Open a Guitar Pro file/);
  expect(screen.getByTestId('no-tab-note').textContent).toMatch(/only Guitar Pro files/);
  fireEvent.click(links[0]);
  expect(api.fetchSheet).not.toHaveBeenCalled();
});

// Live sweep 13 Dec 2026: tab rows read "Solo · ver 2" on the Hebrew site.
test('tab rows name the part and version in Hebrew', async () => {
  localStorage.setItem('caspian-lang', JSON.stringify('he'));
  const tab = (part: string, version: number) => ({
    ...song('Night Heron'), kind: 'tab', part, version, url: `https://ug/tab-${part || 'whole'}-${version}`,
  });
  const card = { ...song('Night Heron'), kind: 'chords', url: 'https://ug/chords', tabs: [tab('solo', 2), tab('', 7), tab('live', 1)] };
  vi.mocked(api.searchSongs).mockImplementation((_q, source) =>
    Promise.resolve(answer(source === 'ug' ? [card as never] : [])));
  render(<SettingsProvider><SongSearch /></SettingsProvider>);
  fireEvent.change(screen.getByPlaceholderText(/חפשו שיר/), { target: { value: 'night heron' } });
  await debounce();
  expect(screen.getAllByTestId('tab-version').map(b => b.querySelector('.version-name')?.textContent)).toEqual(
    ['סולו · גרסה 2', 'כל השיר · גרסה 7', 'Live · גרסה 1']);
  localStorage.clear();
});

// Live sweep 13 Dec 2026: יש לי סיכוי listed UG's tab-only page above Tab4u's chords.
test("a chord sheet comes before another site's tab-only page unless a tab is asked for", async () => {
  const tab = { ...song('Slow Tide'), match: 2, kind: 'tab', url: 'https://ug/tab' };
  const chords = { ...song('Slow Tide'), match: 2, source: 'tab4u', url: 'https://t4u/chords' };
  vi.mocked(api.searchSongs).mockImplementation((_q, source) =>
    Promise.resolve(answer(source === 'ug' ? [tab as never] : [chords as never])));
  render(<SongSearch />);
  typeQuery('slow tide');
  await debounce();
  expect(document.querySelector('.search-result-item .source-badge')?.textContent).toBe('T4U');
  typeQuery('slow tide tab');
  await debounce();
  expect(document.querySelector('.search-result-item .source-badge')?.textContent).toBe('UG');
});

// 2026-12-13 roadmap card: an unrelated song with a tab further down the
// list hid the "no tab" note for the song searched for.
test("an unrelated song's tab doesn't hide the no-tab note", async () => {
  const wanted = { ...song('Slow Tide'), match: 2 };
  const other = { ...song('Slow Tide Rising'), match: 1, kind: 'tab', url: 'https://ug/other-tab' };
  vi.mocked(api.searchSongs).mockImplementation((_q, source) =>
    Promise.resolve(answer(source === 'ug' ? [wanted as never, other as never] : [])));
  render(<SongSearch />);
  typeQuery('slow tide');
  await debounce();
  expect(screen.getByTestId('no-tab-note').textContent).toMatch(/no tab page/i);
});

// Live (2026-12-13): "בהעדר זמיר" on Tab4u has only its words and opened as an
// empty song page. The list now says so before it is opened.
test('a song the site has no chords for is marked in the list', async () => {
  vi.mocked(api.searchSongs).mockImplementation((_q, source) => Promise.resolve(answer(source === 'tab4u'
    ? [{ ...song('בהעדר זמיר', 'tab4u'), kind: 'lyrics' } as never, song('יום שישי', 'tab4u')]
    : [])));
  render(<SongSearch />);
  typeQuery('הדורבנים');
  await debounce();
  expect(screen.getAllByTestId('no-chords')).toHaveLength(1);
  expect(screen.getByText('בהעדר זמיר').closest('.search-result-item')?.textContent).toMatch(/no chords/i);
});

// Live audit (Dec 13 2026): the search box, hints and results were English
// on the Hebrew site.
test('the search speaks Hebrew when the app is in Hebrew', async () => {
  localStorage.setItem('caspian-lang', JSON.stringify('he'));
  vi.mocked(api.searchSongs).mockResolvedValue(answer([song('A'), song('B')]));
  render(<SettingsProvider><SongSearch /></SettingsProvider>);
  expect(screen.getByText(/רוצים גרסה מסוימת/)).toBeTruthy();
  fireEvent.change(screen.getByPlaceholderText(/חפשו שיר/), { target: { value: 'abc' } });
  await debounce();
  expect(screen.getByText(/נמצאו \d+ תוצאות/)).toBeTruthy();
  localStorage.clear();
});

// Roadmap (13 Dec 2026): the note promises a Tab4u sheet shows its tab if it
// has one; a sheet opened without one now says it has none.
test('a sheet opened after the no-tab note says it has no tab either', async () => {
  vi.mocked(api.searchSongs).mockResolvedValue(answer([song('Slow Tide', 'tab4u')]));
  vi.mocked(api.fetchSheet).mockResolvedValue({ title: 'Slow Tide', artist: 'x', key: null, tabs: [] } as never);
  const onSongSelected = vi.fn();
  render(<SongSearch onSongSelected={onSongSelected} />);
  typeQuery('slow tide');
  await debounce();
  expect(screen.getByTestId('no-tab-note')).toBeTruthy();
  await act(async () => { fireEvent.click(screen.getAllByText('Slow Tide')[0]); });
  expect(onSongSelected.mock.calls[0][0].no_tab_found).toBe(true);
});

test('a sheet with a tab is not marked as having none', async () => {
  vi.mocked(api.searchSongs).mockResolvedValue(answer([song('Slow Tide', 'tab4u')]));
  vi.mocked(api.fetchSheet).mockResolvedValue({ title: 'Slow Tide', artist: 'x', key: null, tabs: [{}] } as never);
  const onSongSelected = vi.fn();
  render(<SongSearch onSongSelected={onSongSelected} />);
  typeQuery('slow tide');
  await debounce();
  await act(async () => { fireEvent.click(screen.getAllByText('Slow Tide')[0]); });
  expect(onSongSelected.mock.calls[0][0].no_tab_found).toBeUndefined();
});

// Live (13 Dec 2026, ~23:35-23:50 UTC): Ultimate Guitar blocked the server and
// its searches came back empty, so the app said "No results found".
test('a site the server could not reach is named, not shown as "no results"', async () => {
  vi.mocked(api.searchSongs).mockImplementation((_q, source) =>
    Promise.resolve(source === 'ug'
      ? ({ query: '', total: 0, results: [], unavailable: ['ug'] }) as never
      : answer([])));
  render(<SongSearch />);
  typeQuery('ho hey lumineers');
  await debounce();
  expect(screen.getByText(/ultimate guitar didn't answer/i)).toBeTruthy();
  expect(screen.queryByText(/no results found/i)).toBeNull();
});

test('when Ultimate Guitar did not answer, the app does not claim it has no tab page', async () => {
  vi.mocked(api.searchSongs).mockImplementation((_q, source) =>
    Promise.resolve(source === 'ug'
      ? ({ query: '', total: 0, results: [], unavailable: ['ug'] }) as never
      : answer([song('Ho Hey', 'tab4u')])));
  render(<SongSearch />);
  typeQuery('ho hey lumineers');
  await debounce();
  expect(screen.getByText('Ho Hey')).toBeTruthy();
  expect(screen.getByText(/ultimate guitar didn't answer/i)).toBeTruthy();
  expect(screen.queryByTestId('no-tab-note')).toBeNull();
});
