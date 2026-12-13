import { describe, expect, test } from 'vitest';
import { chordWhy, plainChord, rootPc } from './chordWhy';
import { getTranslations } from './i18n';
import type { ChordAnalysis, Key } from '../types';

const C: Key = { root_name: 'C', root: 0, mode: 'major', scale_pitches: [0, 2, 4, 5, 7, 9, 11] };
const en = getTranslations('en');
const he = getTranslations('he');

function chord(over: Partial<ChordAnalysis>): ChordAnalysis {
  return {
    symbol: 'C', root_name: 'C', root: 0, quality: 'major', bass_name: 'C', bass: 0, pitches: [0, 4, 7],
    is_inverted: false, roman_numeral: 'I', is_diatonic: true, diatonic_in_scales: [], interpretations: [],
    bass_motion_from_previous: null, common_tones_with_previous: [], common_tones_with_next: [],
    deceptive_resolution: null, secondary_dominant: null, harmonic_function: null, ...over,
  };
}

const A7 = chord({ symbol: 'A7', root_name: 'A', root: 9, quality: 'dominant7', bass: 9, pitches: [9, 1, 4, 7], roman_numeral: 'VI7', is_diatonic: false, secondary_dominant: 'V7/ii', interpretations: [{ type: 'secondary_dominant', detail: 'V7/ii', confidence: 0.9 }] });
const Fm = chord({ symbol: 'Fm', root_name: 'F', root: 5, quality: 'minor', bass: 5, pitches: [5, 8, 0], roman_numeral: 'iv', is_diatonic: false, interpretations: [{ type: 'borrowed', detail: 'Borrowed from C Natural Minor', confidence: 0.8 }] });
const Bb = chord({ symbol: 'Bb', root_name: 'Bb', root: 10, bass: 10, pitches: [10, 2, 5], roman_numeral: 'bVII', is_diatonic: false, interpretations: [{ type: 'borrowed', detail: 'Borrowed from C Mixolydian', confidence: 0.8 }] });

describe('why', () => {
  test('a diatonic chord says its numeral, key and job', () => {
    const G = chord({ symbol: 'G', root_name: 'G', root: 7, roman_numeral: 'V', harmonic_function: 'dominant' });
    expect(chordWhy(G, C, en)).toBe('G is V in C Major: it pulls back home, to C.');
    expect(chordWhy(chord({ harmonic_function: 'tonic' }), C, en)).toContain('home, where the music rests');
  });

  test('a secondary dominant names the chord it pulls to, when the song goes there', () => {
    expect(chordWhy(A7, C, en, 'C', 'Dm')).toBe('A7 acts as the V of Dm: it pulls toward Dm, and the song goes there next.');
    expect(chordWhy(A7, C, en, 'C', 'F')).toBe('A7 acts as the V of ii, so the ear expects that chord next.');
  });

  test('a borrowed chord names its source scale, in the reader’s language', () => {
    expect(chordWhy(Fm, C, en)).toContain('It comes from C Natural Minor');
    expect(chordWhy(Fm, C, he)).toContain('מושאל מ-C מינור טבעי');
    expect(chordWhy(Bb, C, en)).toContain('C Mixolydian');
  });

  test('a diminished chord between two chords is a passing chord', () => {
    const dim = chord({ symbol: 'C#dim', root_name: 'C#', root: 1, quality: 'diminished', pitches: [1, 4, 7], is_diatonic: false, interpretations: [{ type: 'rootless_dom7b9', detail: 'Rootless A7♭9', confidence: 0.8 }] });
    expect(chordWhy(dim, C, en, 'C', 'Dm')).toBe('C#dim is a passing chord: it slides from C to Dm.');
  });

  test('a deceptive cadence says what the ear expected', () => {
    const G7 = chord({ symbol: 'G7', root_name: 'G', root: 7, roman_numeral: 'V7', harmonic_function: 'dominant', deceptive_resolution: 'Deceptive: G7 expected → C, got → Am' });
    expect(chordWhy(G7, C, en, 'C', 'Am')).toBe('G7 pulls home, so the ear expects C. The song goes to Am instead: that surprise is a deceptive cadence.');
  });
});

describe('plain chord to compare with', () => {
  test('the key’s own chord on the same root', () => {
    expect(plainChord(A7, C)?.symbol).toBe('Am');
    expect(plainChord(A7, C)?.pitches).toEqual([9, 0, 4]);
    expect(plainChord(Fm, C)?.symbol).toBe('F');
  });
  test('none for a diatonic chord or a root outside the key', () => {
    expect(plainChord(chord({}), C)).toBeNull();
    expect(plainChord(Bb, C)).toBeNull();
  });
  test('roots', () => {
    expect([rootPc('Dm7'), rootPc('Bb'), rootPc('F#m'), rootPc('x')]).toEqual([2, 10, 6, null]);
  });
});

test('a dominant held before the surprise names the chord it lands on, not the next one', () => {
  const G = chord({ symbol: 'G', root_name: 'G', root: 7, roman_numeral: 'V', harmonic_function: 'dominant', deceptive_resolution: 'Deceptive: G expected → C, got → Am' });
  expect(chordWhy(G, C, en, 'Dm', 'G7')).toContain('The song goes to Am instead');
});
