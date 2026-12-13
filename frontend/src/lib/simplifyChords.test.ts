import { describe, expect, it } from 'vitest';
import { simplifyChordSymbol, simplifyChanges, simplifiedPitches } from './simplifyChords';

describe('simplifyChordSymbol', () => {
  it('turns a diminished chord into the dominant 7th it stands for', () => {
    expect(simplifyChordSymbol('D#dim')).toEqual({ symbol: 'B7', reasons: ['dim'] });
    expect(simplifyChordSymbol('G#dim7')?.symbol).toBe('E7');
    expect(simplifyChordSymbol('C#°7')?.symbol).toBe('A7');
    expect(simplifyChordSymbol('Ebdim', true)?.symbol).toBe('B7');
  });
  it('turns a half-diminished chord into the minor chord a minor third up', () => {
    expect(simplifyChordSymbol('Bm7b5')).toEqual({ symbol: 'Dm', reasons: ['halfdim'] });
    expect(simplifyChordSymbol('Dø7', true)?.symbol).toBe('Fm');
  });
  it('keeps the 7th of an extended dominant', () => {
    expect(simplifyChordSymbol('G13')).toEqual({ symbol: 'G7', reasons: ['domExt'] });
    expect(simplifyChordSymbol('E7#9')?.symbol).toBe('E7');
    expect(simplifyChordSymbol('A7sus4')).toEqual({ symbol: 'A7', reasons: ['sus'] });
  });
  it('drops colour notes, sus and bass notes', () => {
    expect(simplifyChordSymbol('Cmaj7')).toEqual({ symbol: 'C', reasons: ['color'] });
    expect(simplifyChordSymbol('Am7')).toEqual({ symbol: 'Am', reasons: ['color'] });
    expect(simplifyChordSymbol('C6/9')).toEqual({ symbol: 'C', reasons: ['color'] });
    expect(simplifyChordSymbol('Dsus4')).toEqual({ symbol: 'D', reasons: ['sus'] });
    expect(simplifyChordSymbol('C/G')).toEqual({ symbol: 'C', reasons: ['bass'] });
    expect(simplifyChordSymbol('Caug')).toEqual({ symbol: 'C', reasons: ['aug'] });
  });
  it('leaves plain chords and unknown qualities alone', () => {
    for (const s of ['C', 'Am', 'G7', 'E5', 'Cxyz']) expect(simplifyChordSymbol(s)).toBeNull();
  });
});

describe('simplifyChanges / simplifiedPitches', () => {
  it('lists each change once, in order', () => {
    expect(simplifyChanges(['C', 'D#dim', 'Em', 'D#dim', 'Am7']).map(c => `${c.from}>${c.to}`)).toEqual(['D#dim>B7', 'Am7>Am']);
  });
  it('gives B7 the notes B D# F# A', () => {
    expect(simplifiedPitches('B7')).toEqual({ root: 11, pitches: [11, 3, 6, 9] });
  });
});
