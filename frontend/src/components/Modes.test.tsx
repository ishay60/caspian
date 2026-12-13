import { render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it } from 'vitest';
import { SectionModeLine } from './SectionTheory';
import { LearnPage } from './LearnPage';
import { SettingsProvider } from '../lib/settingsContext';
import { LEARN_TOPICS } from '../lib/learnContent';
import { modeText, transposeMode } from '../lib/modes';
import { getTranslations } from '../lib/i18n';
import type { ChordAnalysis, Section } from '../types';

const chord = (symbol: string) => ({ symbol, interpretations: [] }) as unknown as ChordAnalysis;

// A section of an A minor song that sits on F -> E (E Freygish).
const freygish: Section = {
  name: 'Verse',
  chords: ['F', 'E', 'E', 'Dm'].map(chord),
  key: { root_name: 'A', root: 9, mode: 'natural_minor', scale_pitches: [] },
  mode: { mode: 'phrygian_dominant', tonic: 4, tonic_name: 'E', signature: 'bII iv vii' },
};

describe('modes', () => {
  beforeEach(() => localStorage.clear());

  it("names a section's own mode, its home chord and its signature chords, with a link to learn it", () => {
    render(<SettingsProvider><SectionModeLine section={freygish} /></SettingsProvider>);
    const line = screen.getByTestId('section-mode');
    expect(line.textContent).toContain('E Phrygian dominant (Freygish)');
    expect(line.textContent).toContain('bII, iv, vii');
    expect(line.querySelector('a')?.getAttribute('href')).toBe('#learn-mode-phrygian_dominant');
  });

  it('says it in Hebrew', () => {
    localStorage.setItem('caspian-lang', JSON.stringify('he'));
    render(<SettingsProvider><SectionModeLine section={freygish} /></SettingsProvider>);
    expect(screen.getByTestId('section-mode').textContent).toContain('E פריגי דומיננטי (פריגיש)');
  });

  it('moves the home chord with the song', () => {
    expect(transposeMode(freygish.mode, 2, false)?.tonic_name).toBe('F#');
    expect(modeText(transposeMode(freygish.mode, 1, true)!, getTranslations('en'))).toBe('F Phrygian dominant (Freygish)');
  });

  it('the Learn page has a section for every mode, under Modes, each with notes, an example and sources', () => {
    render(<SettingsProvider><LearnPage onClose={() => {}} /></SettingsProvider>);
    const modes = ['ionian', 'dorian', 'phrygian', 'phrygian_dominant', 'lydian', 'mixolydian', 'aeolian', 'locrian'];
    const chips = screen.getByTestId('learn-children-modes').querySelectorAll('a');
    expect([...chips].map(a => a.getAttribute('href'))).toEqual(modes.map(m => `#learn-mode-${m}`));
    for (const m of modes) {
      const topic = screen.getByTestId(`learn-mode-${m}`);
      expect(topic.querySelector('a[href^="https://"]')).toBeTruthy();
      expect(screen.getByTestId(`learn-play-mode-${m}`)).toBeTruthy();
    }
    // Every song named as an example links to where that is said.
    for (const t of LEARN_TOPICS) for (const s of t.songs ?? []) expect(s.url).toMatch(/^https:\/\//);
    expect(screen.getByTestId('learn-songs-mode-phrygian_dominant').textContent).toContain('Hava Nagila');
  });
});
