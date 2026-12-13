import { render, screen, waitFor } from '@testing-library/react';
import { test, expect, vi } from 'vitest';
import { SettingsProvider } from '../lib/settingsContext';
import TabPlayer from './TabPlayer';

const calls: { load?: Uint8Array; tex?: string } = {};
const ev = () => ({ on: vi.fn() });
vi.mock('@coderline/alphatab', () => ({
  AlphaTabApi: class {
    playerReady = ev(); playerStateChanged = ev(); renderFinished = ev(); playedBeatChanged = ev(); error = ev(); scoreLoaded = ev();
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
