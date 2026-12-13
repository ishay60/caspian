import { describe, it, expect } from 'vitest';
import { keyRootName, keyUsesFlats, transposeChordSymbol } from './transpose';

describe('key names', () => {
  it('names keys with the fewest sharps or flats', () => {
    expect(keyRootName(8, 'major')).toBe('Ab');      // not G# major (8 sharps)
    expect(keyRootName(8, 'natural_minor')).toBe('G#');
    expect(keyRootName(10, 'major')).toBe('Bb');
    expect(keyRootName(3, 'natural_minor')).toBe('Eb');
    expect(keyRootName(1, 'natural_minor')).toBe('C#');
  });

  it('knows which keys are written with flats', () => {
    expect(keyUsesFlats(5, 'major')).toBe(true);           // F
    expect(keyUsesFlats(2, 'natural_minor')).toBe(true);   // D minor
    expect(keyUsesFlats(11, 'major')).toBe(false);         // B
    expect(keyUsesFlats(9, 'natural_minor')).toBe(false);  // A minor
  });

  it('spells moved chords with flats in a flat key', () => {
    // Hey Jude's capo shapes in D, moved up to F (where it sounds): C → Eb, not D#.
    expect(transposeChordSymbol('C', 3, true)).toBe('Eb');
    expect(transposeChordSymbol('A/C#', 3, true)).toBe('C/E');
    expect(transposeChordSymbol('G', 3, false)).toBe('A#');
  });
});
