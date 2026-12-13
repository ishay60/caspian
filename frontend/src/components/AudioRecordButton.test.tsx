// Record button: the clip reaches the reader, the mic is always released.
import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { SettingsProvider } from '../lib/settingsContext';
import { AudioRecordButton } from './AudioRecordButton';

const track = { stop: vi.fn() };
const stream = { getTracks: () => [track] } as unknown as MediaStream;
let getUserMedia: ReturnType<typeof vi.fn>;

class FakeRecorder {
  static isTypeSupported = (t: string) => t === 'audio/webm';
  static last: FakeRecorder | null = null;
  state: 'inactive' | 'recording' = 'inactive';
  mimeType: string;
  ondataavailable: ((e: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;
  onerror: (() => void) | null = null;
  constructor(_s: MediaStream, opts?: { mimeType?: string }) { this.mimeType = opts?.mimeType ?? ''; FakeRecorder.last = this; }
  start() { this.state = 'recording'; }
  stop() {
    this.state = 'inactive';
    this.ondataavailable?.({ data: new Blob(['abc'], { type: this.mimeType }) });
    this.onstop?.();
  }
}

beforeEach(() => {
  track.stop.mockClear();
  getUserMedia = vi.fn(() => Promise.resolve(stream));
  Object.defineProperty(navigator, 'mediaDevices', { value: { getUserMedia }, configurable: true });
  vi.stubGlobal('MediaRecorder', FakeRecorder);
  FakeRecorder.last = null;
});
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

const setup = (onClip = vi.fn()) => {
  const r = render(<SettingsProvider><AudioRecordButton onClip={onClip} /></SettingsProvider>);
  return { onClip, ...r, button: () => screen.getByTestId('audio-record') };
};

test('records, then Stop hands the clip over and turns the mic off', async () => {
  const { onClip, button } = setup();
  await act(async () => { fireEvent.click(button()); });
  expect(getUserMedia).toHaveBeenCalledWith({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
  expect(button()).toHaveAttribute('aria-pressed', 'true');
  expect(button().textContent).toMatch(/Stop \(0 \/ 30 s\)/);
  act(() => { fireEvent.click(button()); });
  expect(onClip).toHaveBeenCalledTimes(1);
  expect((onClip.mock.calls[0][0] as Blob).type).toBe('audio/webm');
  expect(track.stop).toHaveBeenCalled();
  expect(button()).toHaveAttribute('aria-pressed', 'false');
});

test('stops by itself at 30 seconds', async () => {
  vi.useFakeTimers();
  const { onClip, button } = setup();
  await act(async () => { fireEvent.click(button()); });
  act(() => { vi.advanceTimersByTime(29_000); });
  expect(onClip).not.toHaveBeenCalled();
  act(() => { vi.advanceTimersByTime(1_100); });
  expect(onClip).toHaveBeenCalledTimes(1);
  expect(track.stop).toHaveBeenCalled();
});

test('Stop while the browser asks: the mic is released when permission arrives, no clip', async () => {
  let allow!: (s: MediaStream) => void;
  getUserMedia.mockImplementation(() => new Promise(r => { allow = r; }));
  const { onClip, button } = setup();
  act(() => { fireEvent.click(button()); });
  expect(button().textContent).toMatch(/Allow the microphone/);
  act(() => { fireEvent.click(button()); });
  await act(async () => { allow(stream); });
  expect(track.stop).toHaveBeenCalled();
  expect(FakeRecorder.last).toBeNull();
  expect(onClip).not.toHaveBeenCalled();
});

test('leaving the page while recording turns the mic off and drops the clip', async () => {
  const { onClip, button, unmount } = setup();
  await act(async () => { fireEvent.click(button()); });
  unmount();
  expect(track.stop).toHaveBeenCalled();
  expect(onClip).not.toHaveBeenCalled();
});

test('blocked microphone says how to allow it', async () => {
  getUserMedia.mockRejectedValue(new DOMException('no', 'NotAllowedError'));
  const { button } = setup();
  await act(async () => { fireEvent.click(button()); });
  expect(screen.getByTestId('audio-record-error').textContent).toMatch(/blocked/);
  expect(button()).toHaveAttribute('aria-pressed', 'false');
});

test('a browser without MediaRecorder points to opening a file', async () => {
  vi.stubGlobal('MediaRecorder', undefined);
  const { button } = setup();
  await act(async () => { fireEvent.click(button()); });
  expect(getUserMedia).not.toHaveBeenCalled();
  expect(screen.getByTestId('audio-record-error').textContent).toMatch(/cannot record/);
});
