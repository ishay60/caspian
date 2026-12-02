import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, expect, test, vi } from 'vitest';
import App from '../App';
import * as api from '../api';

vi.mock('../api', async (orig) => ({ ...(await orig<typeof import('../api')>()), analyzeChords: vi.fn(), detectFormat: vi.fn(() => new Promise(() => {})) }));
afterEach(() => vi.resetAllMocks());
vi.stubGlobal('IntersectionObserver', class { observe() {} unobserve() {} disconnect() {} });

const SONG = 'title: Test\n[verse]\nAm F C G';
const result = {
  title: 'Test', artist: '', key: { root_name: 'A', root: 9, mode: 'natural_minor', scale_pitches: [9, 11, 0, 2, 4, 5, 7] },
  sections: [], 
};

// Live bug (2026-12-02): "Edit input" opened an empty box; the pasted song was gone.
test('Edit input shows the text that was analysed', async () => {
  vi.mocked(api.analyzeChords).mockResolvedValue(result as never);
  render(<App />);
  fireEvent.click(screen.getByRole('tab', { name: /paste/i }));
  fireEvent.change(screen.getByRole('textbox', { name: /chord sheet/i }), { target: { value: SONG } });
  fireEvent.click(screen.getByRole('button', { name: /analy[sz]e/i }));
  fireEvent.click(await screen.findByRole('button', { name: /edit input/i }));
  expect((screen.getByRole('textbox', { name: /chord sheet/i }) as HTMLTextAreaElement).value).toBe(SONG);
});

test('switching tabs keeps what was typed', () => {
  render(<App />);
  fireEvent.click(screen.getByRole('tab', { name: /paste/i }));
  fireEvent.change(screen.getByRole('textbox', { name: /chord sheet/i }), { target: { value: SONG } });
  fireEvent.click(screen.getByRole('tab', { name: /search/i }));
  fireEvent.click(screen.getByRole('tab', { name: /paste/i }));
  expect((screen.getByRole('textbox', { name: /chord sheet/i }) as HTMLTextAreaElement).value).toBe(SONG);
});
