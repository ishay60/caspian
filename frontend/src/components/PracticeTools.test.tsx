// Practice tools for teachers and students (13 Dec 2026): chord diagrams for
// every chord in the song, loop a section in Play, count-in and click for tabs.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, expect, test, vi } from 'vitest';
import { SettingsProvider } from '../lib/settingsContext';
import type { ChordAnalysis, Section } from '../types';

// The section loop's sound engine, replaced so the test can drive its clock.
const engines: { cb: { onCursorChange: (c: unknown) => void; onCountIn?: (b: number | null) => void }; config: Record<string, unknown>; chords: unknown[]; beats: number; played: boolean; stopped: boolean }[] = [];
vi.mock('../lib/playbackEngine', () => ({
  PlaybackEngine: class {
    rec: (typeof engines)[number];
    constructor(cb: (typeof engines)[number]['cb'], config: Record<string, unknown>) {
      this.rec = { cb, config: { ...config }, chords: [], beats: 0, played: false, stopped: false };
      engines.push(this.rec);
    }
    loadChords(chords: unknown[], beats: number) { this.rec.chords = chords; this.rec.beats = beats; }
    updateConfig(p: Record<string, unknown>) { Object.assign(this.rec.config, p); }
    play() { this.rec.played = true; }
    stop() { this.rec.stopped = true; }
    destroy() { this.rec.stopped = true; }
  },
}));
vi.mock('../lib/uberchord', () => ({ fetchUberchordVoicings: async () => [] }));

const ROOT: Record<string, number> = { A: 9, B: 11, C: 0, D: 2, E: 4, F: 5, G: 7 };
const chord = (symbol: string) => ({
  symbol, root_name: symbol[0], root: ROOT[symbol[0]], quality: '', bass_name: symbol[0], bass: ROOT[symbol[0]],
  pitches: [], is_inverted: false, roman_numeral: 'I', is_diatonic: true, diatonic_in_scales: [], interpretations: [],
  bass_motion_from_previous: null, common_tones_with_previous: [], common_tones_with_next: [],
  deceptive_resolution: null, secondary_dominant: null,
}) as unknown as ChordAnalysis;

const verse: Section = {
  name: 'Verse',
  chords: [chord('Am'), chord('D/F#'), chord('Bm7b5'), chord('Am')],
  lines: [{ chords: [[0, 'Am'], [4, 'D/F#'], [9, 'Bm7b5'], [14, 'Am']], lyrics: 'one two three four five six' }],
};
const chorus: Section = { name: 'Chorus', chords: [chord('F'), chord('G')] };

beforeEach(() => { localStorage.clear(); engines.length = 0; });

test('every chord in the song gets a guitar diagram, once, in the order it first appears', async () => {
  const { SongChords } = await import('./SongChords');
  render(<SettingsProvider><SongChords sections={[verse, chorus]} /></SettingsProvider>);
  fireEvent.click(screen.getByTestId('song-chords-toggle'));
  const boxes = screen.getAllByTestId('song-chord');
  expect(boxes.map(b => b.querySelector('span')!.textContent)).toEqual(['Am', 'D/F#', 'Bm7b5', 'F', 'G']);
  const frets = boxes.map(b => b.querySelector('svg')!.getAttribute('data-frets'));
  expect(frets).toEqual(['x,0,2,2,1,0', '2,x,0,2,3,2', 'x,2,3,2,3,x', '1,3,3,2,1,1', '3,2,0,0,0,3']);
});

test('the chord diagrams button speaks Hebrew on the Hebrew site', async () => {
  localStorage.setItem('caspian-lang', JSON.stringify('he'));
  const { SongChords } = await import('./SongChords');
  render(<SettingsProvider><SongChords sections={[verse]} /></SettingsProvider>);
  expect(screen.getByTestId('song-chords-toggle').textContent).toContain('הצגת דיאגרמות אקורדים');
});

test('tapping a chord shows its common shape, not a computed guess', async () => {
  const { GuitarDiagram } = await import('./GuitarDiagram');
  render(<SettingsProvider><GuitarDiagram pitches={[11, 2, 5, 9]} root={11} color="#000" symbol="Bm7b5" /></SettingsProvider>);
  const svg = screen.getByRole('img');
  expect(svg.getAttribute('data-frets')).toBe('x,2,3,2,3,x');
  expect(screen.getByTestId('guitar-diagram').textContent).toContain('Common shape');
});

test('Loop plays one section over and over, with a count-in, and marks the chord sounding', async () => {
  const { PlayView } = await import('./PlayView');
  render(<SettingsProvider><PlayView sections={[verse, chorus]} onSelect={() => {}} /></SettingsProvider>);
  const [, chorusLoop] = screen.getAllByTestId('section-loop');
  fireEvent.click(chorusLoop);
  expect(engines).toHaveLength(1);
  const e = engines[0];
  expect(e.played).toBe(true);
  expect(e.config).toMatchObject({ countIn: true, metronome: true, bpm: 80, loopRange: null });
  expect((e.chords as ChordAnalysis[]).map(c => c.symbol)).toEqual(['F', 'G']);
  expect(e.beats).toBe(4);
  expect(chorusLoop.getAttribute('aria-pressed')).toBe('true');

  act(() => e.cb.onCountIn?.(2));
  expect(screen.getByTestId('loop-count').textContent).toContain('2');
  act(() => e.cb.onCursorChange({ barIndex: 1, chordIndexInBar: 0, beat: 1, beatsPerBar: 4 }));
  const playing = screen.getAllByTestId('play-chord').filter(b => b.getAttribute('data-playing') === 'true');
  expect(playing.map(b => b.textContent)).toEqual(['G']);

  // Tempo changes while it plays; the click can be switched off.
  fireEvent.click(screen.getByRole('button', { name: 'Loop faster (+5 BPM)' }));
  expect(screen.getByTestId('loop-bpm').textContent).toBe('85 BPM');
  expect(e.config.bpm).toBe(85);
  fireEvent.click(screen.getByRole('checkbox', { name: 'Click' }));
  expect(e.config.metronome).toBe(false);

  // Two beats a chord: the same section starts again with the new length.
  fireEvent.change(screen.getByTestId('loop-beats'), { target: { value: '2' } });
  expect(engines).toHaveLength(2);
  expect(engines[1].beats).toBe(2);
  expect(engines[0].stopped).toBe(true);

  fireEvent.click(screen.getAllByTestId('section-loop')[1]);
  expect(engines[1].stopped).toBe(true);
  expect(screen.queryByTestId('loop-controls')).toBeNull();
  // The first test here loads PlayView cold; on a busy CI runner that alone
  // took over 5 s (Tests on 0eeb31b, 14 Dec 2026), while the test runs in 0.6 s locally.
}, 20_000);

test('looping another section stops the first', async () => {
  const { PlayView } = await import('./PlayView');
  render(<SettingsProvider><PlayView sections={[verse, chorus]} onSelect={() => {}} /></SettingsProvider>);
  const [verseLoop, chorusLoop] = screen.getAllByTestId('section-loop');
  fireEvent.click(verseLoop);
  fireEvent.click(chorusLoop);
  expect(engines[0].stopped).toBe(true);
  expect(engines[1].played).toBe(true);
  expect(verseLoop.getAttribute('aria-pressed')).toBe('false');
});

test('the loop controls speak Hebrew on the Hebrew site', async () => {
  localStorage.setItem('caspian-lang', JSON.stringify('he'));
  const { PlayView } = await import('./PlayView');
  render(<SettingsProvider><PlayView sections={[chorus]} onSelect={() => {}} /></SettingsProvider>);
  fireEvent.click(screen.getByTestId('section-loop'));
  expect(screen.getByTestId('section-loop').textContent).toContain('עצירה');
  expect(screen.getByTestId('loop-controls').textContent).toContain('פעמות לאקורד');
  await waitFor(() => expect(screen.getByRole('button', { name: 'לולאה מהר יותר (+5 BPM)' })).toBeTruthy());
});
