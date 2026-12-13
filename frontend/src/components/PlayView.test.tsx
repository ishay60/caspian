import { fireEvent, render, screen, within } from '@testing-library/react';
import { expect, test, vi } from 'vitest';
import { PlayView } from './PlayView';
import { transposeSection } from './AnalysisView';
import type { Section } from '../types';

const ROOT: Record<string, number> = { A: 9, D: 2, G: 7 };
const chord = (symbol: string) => ({
  symbol, root_name: symbol[0], root: ROOT[symbol[0]], quality: symbol.endsWith('m') ? 'minor' : 'major',
  bass_name: symbol[0], bass: ROOT[symbol[0]], pitches: [], is_inverted: false, roman_numeral: '',
  is_diatonic: true, diatonic_in_scales: [], interpretations: [], bass_motion_from_previous: null,
  common_tones_with_previous: [], common_tones_with_next: [], deceptive_resolution: null, secondary_dominant: null,
});

const verse: Section = {
  name: 'בית',
  chords: [chord('Dm'), chord('Gm')],
  lines: [{ chords: [[4, 'Gm'], [19, 'Dm']], lyrics: 'לקחת את ידי בידך ואמרת לי' }],
};
const intro: Section = { name: 'פתיחה', chords: [chord('Am'), chord('D')] };

test('the Play view shows the song as chords over right-to-left lyrics', () => {
  render(<PlayView sections={[intro, verse]} />);
  expect(screen.getByRole('heading', { name: 'בית' })).toBeTruthy();
  const line = screen.getByText('ואמרת לי').closest('[dir]')!;
  expect(line.getAttribute('dir')).toBe('rtl');
  // reading (playing) order
  expect(within(line as HTMLElement).getAllByTestId('play-chord').map(e => e.textContent)).toEqual(['Dm', 'Gm']);
  // a section without lyrics still shows its chords
  expect(screen.getByText('Am')).toBeTruthy();
});

// Live bug (2026-12-02): transposing changed the badges but not the chords
// written over the lyrics.
test('transposing moves the chords over the lyrics too', () => {
  const up = transposeSection(verse, 2);
  expect(up.lines![0].chords.map(([, s]) => s)).toEqual(['Am', 'Em']);
});

// Live bug (2026-12-03): a song pasted as "chords | lyrics" showed no words.
test('a "chords | lyrics" line shows its chords in playing order over the whole line', () => {
  const pasted: Section = {
    name: 'פזמון',
    chords: [chord('Am'), chord('D'), chord('G')],
    lines: [{ chords: [[0, 'Am'], [3, 'D'], [5, 'G']], lyrics: 'יום שישי חזר', aligned: false }],
  };
  render(<PlayView sections={[pasted]} />);
  const words = screen.getByText('יום שישי חזר'); // not cut into pieces by guessed positions
  const line = words.closest('[dir]')!;
  expect(line.getAttribute('dir')).toBe('rtl');
  expect(within(line as HTMLElement).getAllByTestId('play-chord').map(e => e.textContent)).toEqual(['Am', 'D', 'G']);
});

// Asked 2026-12-03: tapping a chord in the Play view should explain it.
test('tapping a chord selects that chord of the song', () => {
  const onSelect = vi.fn();
  render(<PlayView sections={[intro, verse]} onSelect={onSelect} />);
  fireEvent.click(screen.getByRole('button', { name: 'Gm' }));
  expect(onSelect).toHaveBeenCalledWith(1, 1); // verse, its 2nd chord in playing order
  fireEvent.click(screen.getByRole('button', { name: 'D' }));
  expect(onSelect).toHaveBeenCalledWith(0, 1); // a section shown as a chord row
});

test('a repeated chord selects the right occurrence', () => {
  const onSelect = vi.fn();
  const s: Section = {
    name: 'v',
    chords: [chord('Am'), chord('D'), chord('Am')],
    lines: [{ chords: [[0, 'Am'], [3, 'D'], [5, 'Am']], lyrics: 'one two three', aligned: false }],
  };
  render(<PlayView sections={[s]} onSelect={onSelect} selected={{ s: 0, c: 2 }} />);
  const [first, , last] = screen.getAllByTestId('play-chord');
  expect(last.getAttribute('aria-pressed')).toBe('true');
  expect(first.getAttribute('aria-pressed')).toBe('false');
  fireEvent.click(first);
  expect(onSelect).toHaveBeenCalledWith(0, 0);
});

test('a lyric line with no chord over it still shows its words', () => {
  const chorus: Section = {
    name: 'Chorus 1',
    chords: [chord('A'), chord('D')],
    lines: [
      { chords: [[18, 'A']], lyrics: "'cause I'm going to" },
      { chords: [], lyrics: 'Strawberry fields' },
      { chords: [[0, 'D']], lyrics: '  Nothing is real' },
    ],
  };
  render(<PlayView sections={[chorus]} onSelect={() => {}} />);
  expect(screen.getByText('Strawberry fields')).toBeTruthy();
  expect(screen.getAllByTestId('play-chord').map(e => e.textContent)).toEqual(['A', 'D']);
});

test('a section with tablature shows the tab as written, even with no chords', async () => {
  const { SettingsProvider } = await import('../lib/settingsContext');
  const riff: Section = { name: 'Intro', chords: [] };
  const staff = {
    tuning: ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'], bars: 1, repeat: 1, chords: [], events: [], section: 0,
    lines: ['e|---0---|', 'B|-1---1-|'],
  };
  render(<SettingsProvider><PlayView sections={[riff, intro]} tabsBySection={[[staff]]} /></SettingsProvider>);
  expect(screen.getByRole('heading', { name: 'Intro' })).toBeTruthy();
  expect(screen.getByTestId('tab-staff').textContent).toBe('e|---0---|\nB|-1---1-|');
});

// Live bug (2026-12-12): with larger text, a long stretch of words with no chord
// could not wrap, so the page grew wider than the phone and the header no longer
// filled the top of the screen.
test('a long stretch of words wraps inside the screen', () => {
  const long: Section = {
    name: 'Verse',
    chords: [chord('Dm'), chord('A')],
    lines: [{ chords: [[0, 'Dm'], [60, 'A']], lyrics: 'You feel alright when you hear that music ring out all night long' }],
  };
  render(<PlayView sections={[long]} textScale={1.75} />);
  const words = screen.getByText(/You feel alright/);
  expect(words.style.whiteSpace).toBe('pre-wrap');
  expect((words.parentElement as HTMLElement).style.maxWidth).toBe('100%');
});

test('each staff sits right under the line it follows on the sheet', async () => {
  const { SettingsProvider } = await import('../lib/settingsContext');
  const sec: Section = {
    name: 'Tab',
    chords: [chord('Dm'), chord('A')],
    lines: [{ chords: [[0, 'Dm']], lyrics: 'first' }, { chords: [[0, 'A']], lyrics: 'second' }],
  };
  const staff = (mark: string, line: number) => ({
    tuning: ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'], bars: 1, repeat: 1, chords: [], events: [], section: 0, line,
    lines: [`e|--${mark}--|`],
  });
  const { container } = render(
    <SettingsProvider><PlayView sections={[sec]} tabsBySection={[[staff('1', 1), staff('2', 2)]]} /></SettingsProvider>,
  );
  const text = container.textContent ?? '';
  expect(text.indexOf('first')).toBeLessThan(text.indexOf('e|--1--|'));
  expect(text.indexOf('e|--1--|')).toBeLessThan(text.indexOf('second'));
  expect(text.indexOf('second')).toBeLessThan(text.indexOf('e|--2--|'));
});

// Live bug (2026-12-13): "Edit this tab" showed in Analysis but not in Play,
// the view fetched sheets open in.
test('a tab in Play can be edited', async () => {
  const { SettingsProvider } = await import('../lib/settingsContext');
  const riff: Section = { name: 'Intro', chords: [] };
  const staff = {
    tuning: ['E4', 'B3', 'G3', 'D3', 'A2', 'E2'], bars: 1, repeat: 1, chords: [], events: [], section: 0,
    lines: ['e|---0---|', 'B|-1---1-|'],
  };
  const onEditStaff = vi.fn();
  render(<SettingsProvider><PlayView sections={[riff]} tabsBySection={[[staff]]} onEditStaff={onEditStaff} /></SettingsProvider>);
  fireEvent.click(screen.getByTestId('tab-edit'));
  fireEvent.change(within(screen.getByTestId('tab-staff-editor')).getByRole('textbox'), { target: { value: 'e|---2---|\nB|-1---1-|' } });
  fireEvent.click(screen.getByTestId('tab-edit-apply'));
  expect(onEditStaff).toHaveBeenCalledWith(['e|---0---|', 'B|-1---1-|'], 'e|---2---|\nB|-1---1-|');
});

// Teacher notes jump to a section: Play view sections need the anchor the jump uses.
test('each Play section has its anchor', () => {
  const { container } = render(<PlayView sections={[intro, verse]} />);
  expect(container.querySelector('#section-2')).toBeTruthy();
});
