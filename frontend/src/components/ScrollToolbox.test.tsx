import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { useState } from 'react';
import { ScrollToolbox } from './ScrollToolbox';
import { SettingsProvider } from '../lib/settingsContext';
import { DEFAULT_SPEED, SCROLL_SPEEDS, TEXT_SCALES } from '../hooks/useAutoScroll';

function Harness() {
  const [i, setI] = useState(1);
  return (
    <SettingsProvider>
      <span data-testid="text-index">{i}</span>
      <ScrollToolbox textIndex={i} onTextIndex={n => setI(Math.min(TEXT_SCALES.length - 1, Math.max(0, n)))} />
    </SettingsProvider>
  );
}

let frames: FrameRequestCallback[] = [];
const runFrame = (now: number) => {
  const due = frames; frames = [];
  due.forEach(f => f(now));
};

beforeEach(() => {
  localStorage.clear();
  frames = [];
  vi.stubGlobal('requestAnimationFrame', (f: FrameRequestCallback) => { frames.push(f); return frames.length; });
  vi.stubGlobal('cancelAnimationFrame', () => { frames = []; });
  Object.defineProperty(document.documentElement, 'scrollHeight', { configurable: true, value: 5000 });
  window.scrollY = 0;
  window.scrollBy = vi.fn((_x: number, y: number) => { (window as { scrollY: number }).scrollY += y; }) as unknown as typeof window.scrollBy;
});
afterEach(() => vi.unstubAllGlobals());

test('Auto-scroll scrolls the page at the chosen speed and pauses', () => {
  render(<Harness />);
  const toggle = screen.getByTestId('autoscroll-toggle');
  expect(screen.getByTestId('autoscroll-speed').textContent).toContain(String(DEFAULT_SPEED));
  fireEvent.click(toggle);
  expect(toggle.getAttribute('aria-pressed')).toBe('true');
  act(() => { runFrame(0); runFrame(100); runFrame(200); });
  // 0.2 s at the default speed
  expect(window.scrollY).toBe(Math.floor(SCROLL_SPEEDS[DEFAULT_SPEED - 1] * 0.2));
  fireEvent.click(toggle);
  expect(toggle.getAttribute('aria-pressed')).toBe('false');
  const y = window.scrollY;
  act(() => { runFrame(300); });
  expect(window.scrollY).toBe(y);
});

test('the speed goes up and down within its range and is remembered', () => {
  const { unmount } = render(<Harness />);
  const faster = screen.getByRole('button', { name: 'Scroll faster' });
  for (let i = 0; i < 20; i++) fireEvent.click(faster);
  expect(screen.getByTestId('autoscroll-speed').textContent).toContain(String(SCROLL_SPEEDS.length));
  expect(faster.hasAttribute('disabled')).toBe(true);
  fireEvent.click(screen.getByRole('button', { name: 'Scroll slower' }));
  unmount();
  render(<Harness />);
  expect(screen.getByTestId('autoscroll-speed').textContent).toContain(String(SCROLL_SPEEDS.length - 1));
});

test('Auto-scroll stops by itself at the end of the song', () => {
  render(<Harness />);
  (window as { scrollY: number }).scrollY = 5000 - window.innerHeight - 2;
  const toggle = screen.getByTestId('autoscroll-toggle');
  fireEvent.click(toggle);
  act(() => { runFrame(0); runFrame(100); });
  expect(toggle.getAttribute('aria-pressed')).toBe('false');
});

test('Escape stops auto-scroll', () => {
  render(<Harness />);
  const toggle = screen.getByTestId('autoscroll-toggle');
  fireEvent.click(toggle);
  fireEvent.keyDown(window, { key: 'Escape' });
  expect(toggle.getAttribute('aria-pressed')).toBe('false');
});

test('the text size buttons step through the sizes', () => {
  render(<Harness />);
  fireEvent.click(screen.getByRole('button', { name: 'Larger text' }));
  expect(screen.getByTestId('text-index').textContent).toBe('2');
  fireEvent.click(screen.getByRole('button', { name: 'Smaller text' }));
  fireEvent.click(screen.getByRole('button', { name: 'Smaller text' }));
  expect(screen.getByTestId('text-index').textContent).toBe('0');
  expect(screen.getByRole('button', { name: 'Smaller text' }).hasAttribute('disabled')).toBe(true);
});
