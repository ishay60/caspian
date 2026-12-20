import { render, screen, waitFor } from '@testing-library/react';
import { test, expect, vi } from 'vitest';
import { SettingsProvider } from '../lib/settingsContext';
import TabPlayer from './TabPlayer';

type Fake = Record<string, unknown> & { paused: number; destroyed: number; playerStateChanged: { fire: (x: unknown) => void } };
const calls: { load?: Uint8Array; tex?: string; api?: Record<string, unknown>; made: Fake[] } = { made: [] };
const ev = () => {
  const handlers: ((x: unknown) => void)[] = [];
  return { on: (h: (x: unknown) => void) => { handlers.push(h); }, fire: (x: unknown) => handlers.forEach(h => h(x)) };
};
vi.mock('@coderline/alphatab', () => ({
  AlphaTabApi: class {
    playerReady = ev(); playerStateChanged = ev(); renderFinished = ev(); playedBeatChanged = ev(); error = ev(); scoreLoaded = ev();
    countInVolume = 0; metronomeVolume = 0; playbackSpeed = 1; isLooping = false;
    paused = 0; destroyed = 0;
    constructor() { calls.api = this as unknown as Record<string, unknown>; calls.made.push(this as unknown as Fake); }
    pause() { this.paused++; }
    load(data: Uint8Array) { calls.load = data; }
    tex(t: string) { calls.tex = t; }
    destroy() { this.destroyed++; }
  },
  StaveProfile: { Tab: 0 }, LayoutMode: { Page: 0 }, PlayerMode: { EnabledSynthesizer: 0 }, ScrollMode: { Off: 0 },
  synth: { PlayerState: { Playing: 1 } },
}));

test('a Guitar Pro file is loaded as it is, with its real rhythm, not turned into a text tab', async () => {
  const bytes = new Uint8Array([1, 2, 3]);
  render(<SettingsProvider><TabPlayer file={bytes} /></SettingsProvider>);
  await waitFor(() => expect(calls.load).toBe(bytes));
  expect(calls.tex).toBeUndefined();
  expect(screen.getByTestId('tab-player').textContent).toContain('real rhythm');
});

const staff = {
  tuning: ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'], bars: 1, repeat: 1, chords: [],
  events: [{ bar: 0, notes: [], frets: ['1:0'] }, { bar: 0, notes: [], frets: ['1:3'] }],
};

test('a matching transcription gives a pasted tab its rhythm, when the server offers it', async () => {
  const { SongTitleContext } = await import('../lib/songTitle');
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, json: async () => ({ rhythm: { lengths: [2, 6], bpm: 100, aligned: 1 } }) })));
  render(<SettingsProvider><SongTitleContext.Provider value="Some Song"><TabPlayer tabs={[staff]} /></SongTitleContext.Provider></SettingsProvider>);
  await waitFor(() => expect(screen.getByTestId('tab-player').textContent).toContain('matching Guitar Pro transcription (100%'));
  await waitFor(() => expect(calls.tex).toContain('\\tempo 100'));
  expect(calls.tex).toContain('0.1.8 3.1.4 r.8');
  vi.unstubAllGlobals();
});

test('switched off on the server, the tab keeps one note per beat', async () => {
  const { SongTitleContext } = await import('../lib/songTitle');
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, json: async () => ({}) })));
  render(<SettingsProvider><SongTitleContext.Provider value="Some Song"><TabPlayer tabs={[staff]} /></SongTitleContext.Provider></SettingsProvider>);
  await waitFor(() => expect(fetch).toHaveBeenCalled());
  expect(screen.getByTestId('tab-player').textContent).toContain('No rhythm');
  vi.unstubAllGlobals();
});

// Practice tools (13 Dec 2026): a count-in before the tab starts, on by default,
// and a metronome click, both alphaTab settings (countInVolume, metronomeVolume).
test('the tab player counts in by default and can add a metronome', async () => {
  const { fireEvent } = await import('@testing-library/react');
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, json: async () => ({}) })));
  render(<SettingsProvider><TabPlayer tabs={[staff]} /></SettingsProvider>);
  await waitFor(() => expect(calls.api?.countInVolume).toBe(1));
  expect(calls.api?.metronomeVolume).toBe(0);
  fireEvent.click(screen.getByTestId('tab-metronome'));
  expect(calls.api?.metronomeVolume).toBe(1);
  fireEvent.click(screen.getByTestId('tab-count-in'));
  expect(calls.api?.countInVolume).toBe(0);
  vi.unstubAllGlobals();
});

// 20 Dec 2026: a sheet with two tab parts. Each section hands over a newly filtered
// list on every redraw; the player was torn down and built again each time, so Play
// stopped the moment the page moved, and both players went silent.
test('the same staves in a new list keep the player that is already there', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, json: async () => ({}) })));
  calls.made = [];
  const { rerender } = render(<SettingsProvider><TabPlayer tabs={[{ ...staff }]} /></SettingsProvider>);
  await waitFor(() => expect(calls.made.length).toBe(1));
  rerender(<SettingsProvider><TabPlayer tabs={[{ ...staff }]} /></SettingsProvider>);
  rerender(<SettingsProvider><TabPlayer tabs={[{ ...staff }]} /></SettingsProvider>);
  await new Promise(r => setTimeout(r, 20));
  expect(calls.made[0].destroyed).toBe(0);
  // A different tab is a new score.
  rerender(<SettingsProvider><TabPlayer tabs={[{ ...staff, events: [staff.events[0]] }]} /></SettingsProvider>);
  await waitFor(() => expect(calls.made[0].destroyed).toBe(1));
  vi.unstubAllGlobals();
});

test('one tab plays at a time: starting one pauses the other', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, json: async () => ({}) })));
  calls.made = [];
  render(<SettingsProvider><TabPlayer tabs={[staff]} /></SettingsProvider>);
  await waitFor(() => expect(calls.made.length).toBe(1));
  const [mine] = calls.made;
  // Another player on the page starts: this one pauses.
  document.dispatchEvent(new CustomEvent('caspian-tab-playing', { detail: {} }));
  expect(mine.paused).toBe(1);
  // This one starts: it tells the others, and doesn't pause itself.
  const heard: unknown[] = [];
  const listen = (e: Event) => heard.push((e as CustomEvent).detail);
  document.addEventListener('caspian-tab-playing', listen);
  mine.playerStateChanged.fire({ state: 1 });
  document.removeEventListener('caspian-tab-playing', listen);
  expect(heard).toEqual([mine]);
  expect(mine.paused).toBe(1);
  vi.unstubAllGlobals();
});
