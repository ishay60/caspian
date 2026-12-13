import { describe, expect, it } from 'vitest';
import { cleanNotes, gridStarts, notesToTab, octaveShift, placeChord, powerChordShape, type HeardNote } from './audioNotes';

const n = (t: number, p: number, a = 0.6, d = 0.4): HeardNote => ({ startTimeSeconds: t, durationSeconds: d, pitchMidi: p, amplitude: a });

describe('cleanNotes', () => {
  it('drops a quieter overtone an octave + fifth above a sounding note', () => {
    const out = cleanNotes([n(0, 48), n(0, 52), n(0, 55), n(0, 60), n(0.02, 79, 0.3)]);
    expect(out.map(x => x.pitchMidi).sort()).toEqual([48, 52, 55, 60]);
  });
  it('keeps a real higher note that is louder, and drops very quiet notes', () => {
    expect(cleanNotes([n(0, 60, 0.3), n(0, 72, 0.8)]).map(x => x.pitchMidi)).toEqual([72, 60]);
    expect(cleanNotes([n(0, 60, 0.05)])).toEqual([]);
  });
});

describe('placeChord', () => {
  it('puts each pitch on its own string', () => {
    const m = placeChord([48, 52, 55, 60]); // C E G C, an open C shape: A3 D2 G0 B1
    expect([...m.entries()].sort()).toEqual([[1, 1], [2, 0], [3, 2], [4, 3]]);
  });
});

describe('notesToTab', () => {
  it('writes a six-string staff with frets on the time grid', () => {
    const tab = notesToTab([n(0, 64), n(0.5, 65), n(1, 67)]);
    const lines = tab.split('\n');
    expect(lines).toHaveLength(6);
    expect(lines[0].startsWith('e|-0--')).toBe(true);
    expect(lines.every(l => l.endsWith('|'))).toBe(true);
    expect(new Set(lines.map(l => l.length)).size).toBe(1);
    expect(lines[0]).toContain('1--');
    expect(lines[0]).toContain('3--');
  });
  it('is empty with no notes', () => {
    expect(notesToTab([])).toBe('');
  });
});

describe('recording grid', () => {
  it('writes notes at their 16th, 16 to a bar, and gives each column its place in the bar', () => {
    const notes = [n(0, 64), n(0.3, 66), n(0.3, 59), n(1.2, 67)];
    const tab = notesToTab(notes, { steps: [0, 2, 2, 17] });
    const e = tab.split('\n')[0];
    expect(e.startsWith('e|-0-----2--')).toBe(true);
    expect(e.split('|').length - 2).toBe(2); // two bars
    expect(gridStarts([0, 2, 2, 17])).toEqual([0, 2, 1]);
  });
  it('moves a whole tune by octaves into the guitar, keeping its shape', () => {
    expect(octaveShift([88, 91, 93])).toBe(-12);
    expect(octaveShift([64, 67])).toBe(0);
  });
});

describe('power chords and stray notes (real riffs, 13 Dec 2026)', () => {
  it('writes a power chord in the usual shape, root on the lowest-fret E, A or D string', () => {
    // strings: 0 e, 1 B, 2 G, 3 D, 4 A, 5 E
    expect([...powerChordShape([43, 50])!]).toEqual([[5, 3], [4, 5]]); // G5: E3 A5
    expect([...powerChordShape([49, 56])!]).toEqual([[4, 4], [3, 6]]); // C#5: A4 D6
    expect([...powerChordShape([40, 47, 52])!]).toEqual([[5, 0], [4, 2], [3, 2]]); // E5 open
    expect([...powerChordShape([50, 57, 62])!]).toEqual([[3, 0], [2, 2], [1, 3]]); // D5 open, octave on B
    expect([...powerChordShape([50, 57])!]).toEqual([[4, 5], [3, 7]]); // two-note D5: A5 D7 (Blitzkrieg)
    expect([...powerChordShape([52, 59])!]).toEqual([[4, 7], [3, 9]]); // E5 up the neck: A7 D9
    expect(powerChordShape([48, 52, 55])).toBeNull(); // C major is not a power chord
    expect(placeChord([43, 50]).get(5)).toBe(3);
    expect([...placeChord([40, 52, 59])].sort()).toEqual([[3, 9], [4, 7], [5, 0]]); // open E under A7 D9
  });
  it('does not move a riff an octave for one or two stray notes', () => {
    const riff = [43, 50, 42, 49, 47, 54, 45, 52, 47, 54, 49, 56];
    expect(octaveShift([...riff, 30, 100, 96])).toBe(0);
    expect(octaveShift([88, 91, 93, 95, 89])).toBe(-12);
  });
});
