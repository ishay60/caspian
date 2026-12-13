import { render, screen, waitFor } from '@testing-library/react';
import { test, expect, vi } from 'vitest';
import { SettingsProvider } from '../lib/settingsContext';
import TabPlayer from './TabPlayer';

const calls: { load?: Uint8Array; tex?: string; api?: Record<string, unknown> } = {};
const ev = () => ({ on: vi.fn() });
vi.mock('@coderline/alphatab', () => ({
  AlphaTabApi: class {
    playerReady = ev(); playerStateChanged = ev(); renderFinished = ev(); playedBeatChanged = ev(); error = ev(); scoreLoaded = ev();
    countInVolume = 0; metronomeVolume = 0; playbackSpeed = 1; isLooping = false;
    constructor() { calls.api = this as unknown as Record<string, unknown>; }
    load(data: Uint8Array) { calls.load = data; }
    tex(t: string) { calls.tex = t; }
    destroy() {}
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
