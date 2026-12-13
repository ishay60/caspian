import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { LearnPage } from './LearnPage';
import { SettingsProvider } from '../lib/settingsContext';
import { LEARN_TOPICS, chordSound } from '../lib/learnContent';
import * as engine from '../lib/playbackEngine';

describe('LearnPage', () => {
  beforeEach(() => localStorage.clear());

  it('explains every colour and term, each with a source link and a playable example', () => {
    render(<SettingsProvider><LearnPage onClose={() => {}} /></SettingsProvider>);
    for (const id of ['diatonic', 'secondary_dominant', 'borrowed', 'diminished', 'deceptive', 'other',
      'tritone_sub', 'line_cliche', 'key_area', 'modes']) {
      const topic = screen.getByTestId(`learn-${id}`);
      expect(topic.querySelector('a[href^="https://"]')).toBeTruthy();
      expect(screen.getByTestId(`learn-play-${id}`)).toBeTruthy();
    }
  });

  it('plays the example chords', () => {
    const spy = vi.spyOn(engine, 'playChordsInTurn').mockReturnValue({} as AudioContext);
    render(<SettingsProvider><LearnPage onClose={() => {}} /></SettingsProvider>);
    fireEvent.click(screen.getByTestId('learn-play-borrowed'));
    expect(spy).toHaveBeenCalledWith(['C', 'F', 'Fm', 'C'].map(chordSound), expect.any(Number));
  });

  it('speaks Hebrew in the Hebrew app', () => {
    localStorage.setItem('caspian-lang', JSON.stringify('he'));
    render(<SettingsProvider><LearnPage onClose={() => {}} /></SettingsProvider>);
    expect(screen.getByText('מה הצבעים והמונחים אומרים')).toBeTruthy();
    expect(screen.getAllByText('שאול (ערבוב מודוסים)').length).toBeGreaterThan(0);
  });

  it('every topic has both languages', () => {
    for (const t of LEARN_TOPICS) {
      expect(t.text.en && t.text.he && t.title.en && t.title.he && t.exampleLabel.he).toBeTruthy();
    }
  });
});

describe('chordSound', () => {
  it('reads the qualities the examples use', () => {
    expect(chordSound('Fm')).toEqual({ pitches: [5, 8, 0], bass: 5 });
    expect(chordSound('C#dim7').pitches).toEqual([1, 4, 7, 10]);
    expect(chordSound('Ammaj7').pitches).toEqual([9, 0, 4, 8]);
    expect(chordSound('Am7/G').bass).toBe(7);
    expect(chordSound('Db7').pitches).toEqual([1, 5, 8, 11]);
  });
});
