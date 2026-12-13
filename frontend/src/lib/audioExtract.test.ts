import { describe, expect, it } from 'vitest';
import { backtrackStarts, dropFaint, splitAtDips, estimateTempo, joinAttacks, onsetTimes, quantize, type FrameNote } from './audioExtract';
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
  it('writes a fast eighth-note grid as sixteenths at half the tempo', () => {
    // chords a quarter apart at 90 bpm (0.667 s) with 16th-note runs (0.167 s)
    const starts = [0, 0.667, 1.333, 2.0, 2.167, 2.333, 2.5, 2.667, 3.333, 4.0, 4.167, 4.333, 4.5, 4.667];
    expect(Math.abs(estimateTempo(starts)! - 90)).toBeLessThanOrEqual(1.5);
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

describe('backtrackStarts', () => {
  const grid = (n: number) => Array.from({ length: n }, () => new Array(88).fill(0));
  const f = (s: number, d: number, p = 69): FrameNote => ({ startFrame: s, durationFrames: d, pitchMidi: p, amplitude: 0.5 });
  it('moves a slow attack back to where the pitch is first heard, up to 6 frames', () => {
    const frames = grid(60);
    for (let t = 6; t < 40; t++) frames[t][69 - 21] = 0.8; // heard from frame 6, onset peak at 10
    expect(backtrackStarts([f(10, 30)], frames)[0].startFrame).toBe(6);
  });
  it('gives a repeated note (no dip between) the lag the other notes showed', () => {
    const frames = grid(120);
    const notes = [f(10, 20, 60), f(40, 20, 62), f(70, 20, 64), f(90, 20, 64)];
    for (const n of notes.slice(0, 3)) for (let t = n.startFrame - 5; t < n.startFrame + n.durationFrames; t++) frames[t][n.pitchMidi - 21] = 0.8;
    for (let t = 90; t < 110; t++) frames[t][64 - 21] = 0.8;
    expect(backtrackStarts(notes, frames).map(n => n.startFrame)).toEqual([5, 35, 65, 85]);
  });
});

describe('splitAtDips', () => {
  const on = (n: number, at: number[], p: number) => Array.from({ length: n }, (_, f) => { const r = new Array(88).fill(0.1); if (at.includes(f)) r[p - 21] = 0.7; return r; });
  const note: FrameNote = { startFrame: 0, durationFrames: 80, pitchMidi: 62, amplitude: 0.5 };
  it('splits a held note where the sound dips and the pitch starts again', () => {
    const loud = Array.from({ length: 80 }, (_, f) => (f === 39 ? 0.02 : f === 38 || f === 40 ? 0.06 : 0.2));
    expect(splitAtDips([note], loud, on(80, [43], 62)).map(n => [n.startFrame, n.durationFrames])).toEqual([[0, 39], [40, 40]]);
  });
  it('keeps it whole without a fresh onset, and drops a short tail before the next note', () => {
    const loud = Array.from({ length: 80 }, (_, f) => (f >= 38 && f <= 41 ? 0.02 : 0.2));
    expect(splitAtDips([note], loud, on(80, [], 62))).toHaveLength(1);
    const tail = Array.from({ length: 80 }, (_, f) => (f === 72 ? 0.02 : 0.2));
    expect(splitAtDips([note], tail, on(80, [74], 62)).map(n => [n.startFrame, n.durationFrames])).toEqual([[0, 72]]);
  });
});

describe('dropFaint', () => {
  const note = (t: number, p: number, a: number, d = 0.4): HeardNote => ({ startTimeSeconds: t, durationSeconds: d, pitchMidi: p, amplitude: a });
  const riff = [0, 0.5, 1, 1.5, 2, 2.5, 3, 3.5].map((t, i) => note(t, 43 + (i % 3), 0.75));
  it('drops short faint blips and faint notes under a louder one', () => {
    const blip = note(1.02, 100, 0.34, 0.09); // a squeal over the riff
    const hum = note(2.0, 30, 0.38, 0.26); // a low rumble under a louder chord
    const out = dropFaint([...riff, blip, hum]);
    expect(out).toHaveLength(riff.length);
  });
  it('keeps a quiet note that sounds alone', () => {
    const fade = note(5, 45, 0.38, 0.6);
    expect(dropFaint([...riff, fade])).toContain(fade);
  });
});
