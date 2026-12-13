import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { Tuner } from '../components/Tuner';
import { SettingsProvider } from '../lib/settingsContext';

/* A fake microphone: each getUserMedia call returns a stream whose single
 * track records whether it was stopped. The promise resolves only when the
 * test says so, so we can click Start again while permission is pending. */
type FakeTrack = { stopped: boolean; stop: () => void };
let tracks: FakeTrack[];
let pending: Array<() => void>;

function fakeStream() {
  const track: FakeTrack = { stopped: false, stop() { this.stopped = true; } };
  tracks.push(track);
  return { getTracks: () => [track] } as unknown as MediaStream;
}

class FakeAudioContext {
  sampleRate = 44100;
  resume() { return Promise.resolve(); }
  close() { return Promise.resolve(); }
  createAnalyser() {
    return { fftSize: 2048, smoothingTimeConstant: 0, getFloatTimeDomainData() {} };
  }
  createMediaStreamSource() { return { connect() {}, disconnect() {} }; }
}

beforeEach(() => {
  tracks = [];
  pending = [];
  vi.stubGlobal('AudioContext', FakeAudioContext);
  vi.stubGlobal('requestAnimationFrame', () => 1);
  vi.stubGlobal('cancelAnimationFrame', () => {});
  vi.stubGlobal('navigator', {
    ...navigator,
    mediaDevices: {
      getUserMedia: () => new Promise<MediaStream>((resolve) => pending.push(() => resolve(fakeStream()))),
    },
  });
});
afterEach(() => vi.unstubAllGlobals());

async function grantAll() {
  await act(async () => {
    pending.splice(0).forEach((resolve) => resolve());
  });
}

// Roadmap bug: double-clicking Start opened the mic twice; Stop only released
// the second stream, so the browser kept the microphone on.
test('double-clicking Start then pressing Stop releases every microphone stream', async () => {
  render(<SettingsProvider><Tuner /></SettingsProvider>);
  const start = screen.getByRole('button', { name: /start tuner/i });
  fireEvent.click(start);
  fireEvent.click(start);
  await grantAll();

  fireEvent.click(await screen.findByRole('button', { name: /stop tuner/i }));
  expect(tracks.length).toBeGreaterThan(0);
  expect(tracks.every((t) => t.stopped)).toBe(true);
});

test('closing the tuner while the mic prompt is still open does not leave the mic on', async () => {
  const { unmount } = render(<SettingsProvider><Tuner /></SettingsProvider>);
  fireEvent.click(screen.getByRole('button', { name: /start tuner/i }));
  unmount();
  await grantAll();
  expect(tracks).toHaveLength(1);
  expect(tracks[0].stopped).toBe(true);
});

test('Start, Stop, Start again still works', async () => {
  render(<SettingsProvider><Tuner /></SettingsProvider>);
  fireEvent.click(screen.getByRole('button', { name: /start tuner/i }));
  await grantAll();
  fireEvent.click(await screen.findByRole('button', { name: /stop tuner/i }));
  fireEvent.click(await screen.findByRole('button', { name: /start tuner/i }));
  await grantAll();
  expect(await screen.findByRole('button', { name: /stop tuner/i })).toBeTruthy();
  expect(tracks.map((t) => t.stopped)).toEqual([true, false]);
});
