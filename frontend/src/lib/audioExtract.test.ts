import { describe, expect, it } from 'vitest';
import { estimateTempo, joinAttacks, onsetTimes, quantize, type FrameNote } from './audioExtract';
import type { HeardNote } from './audioNotes';

const h = (t: number, p = 60): HeardNote => ({ startTimeSeconds: t, durationSeconds: 0.3, pitchMidi: p, amplitude: 0.6 });

describe('estimateTempo', () => {
  it('finds the tempo of quarters and eighths', () => {
    // 100 bpm: quarter 0.6 s, eighth 0.3 s
    const starts = [0, 0.6, 1.2, 1.5, 1.8, 2.4, 3.0, 3.3, 3.6, 4.2];
    expect(Math.abs(estimateTempo(starts)! - 100)).toBeLessThanOrEqual(1);
  });
  it('needs at least three notes', () => {
    expect(estimateTempo([0, 0.5])).toBeNull();
  });
});

describe('quantize', () => {
  it('snaps starts to 16ths from the first note', () => {
    expect(quantize([h(1), h(1.16), h(1.58), h(2.21)], 100)).toEqual([0, 1, 4, 8]);
  });
});

describe('onsetTimes', () => {
  it('counts notes struck together once', () => {
    expect(onsetTimes([h(0), h(0.01, 64), h(0.5)])).toEqual([0, 0.5]);
  });
});

describe('joinAttacks', () => {
  it('joins a short attack to the held note of the same pitch right after it', () => {
    const f = (s: number, d: number, p = 72): FrameNote => ({ startFrame: s, durationFrames: d, pitchMidi: p, amplitude: 0.5 });
    const out = joinAttacks([f(10, 4), f(15, 40), f(60, 4, 74)]);
    expect(out.map(x => [x.startFrame, x.durationFrames, x.pitchMidi])).toEqual([[10, 45, 72], [60, 4, 74]]);
  });
});
