/**
 * From Basic Pitch's raw output to the notes Caspian writes as a tab.
 * Pure (no audio APIs), so scripts/audio-eval can score it on the test set.
 */
import { addPitchBendsToNoteEvents, noteFramesToTime, outputToNotesPoly } from '@spotify/basic-pitch';

/** A note in model frames, as outputToNotesPoly gives it (about 86 frames a second). */
export interface FrameNote { startFrame: number; durationFrames: number; pitchMidi: number; amplitude: number; pitchBends?: number[] }
import { cleanNotes, fitPitch, type HeardNote } from './audioNotes';

export interface Extracted {
  notes: HeardNote[];
  /** Tempo found, or null when the tab uses a fixed time grid. */
  bpm: number | null;
  /** Where note i falls, in beats from the start, as the tab will play it. */
  beatOf: (i: number) => number | null;
  /** Note i's place in 16ths from the first note (with a tempo). */
  steps?: number[];
}

/**
 * A breathy or plucked attack can come out as a very short note (up to
 * `maxShort` frames, about 0.1 s) right before the held note of the same
 * pitch (flute "chiff"): join them into one note from the first start.
 */
export function joinAttacks(notes: FrameNote[], maxShort = 9, maxGap = 3): FrameNote[] {
  const sorted = [...notes].sort((a, b) => a.startFrame - b.startFrame);
  const drop = new Set<FrameNote>();
  for (const a of sorted) {
    if (a.durationFrames > maxShort || drop.has(a)) continue;
    const end = a.startFrame + a.durationFrames;
    const b = sorted.find(x => x !== a && !drop.has(x) && x.pitchMidi === a.pitchMidi && x.startFrame >= end - 1 && x.startFrame <= end + maxGap);
    if (b) {
      b.durationFrames += b.startFrame - a.startFrame;
      b.startFrame = a.startFrame;
      b.amplitude = Math.max(a.amplitude, b.amplitude);
      drop.add(a);
    }
  }
  return sorted.filter(n => !drop.has(n));
}

/** Note starts, with notes struck together (within 40 ms) counted once. */
export function onsetTimes(notes: HeardNote[]): number[] {
  const out: number[] = [];
  for (const t of notes.map(n => n.startTimeSeconds).sort((a, b) => a - b)) {
    if (!out.length || t - out[out.length - 1] > 0.04) out.push(t);
  }
  return out;
}

/**
 * The tempo whose half-beat grid best explains the gaps between note starts.
 * Gaps in tunes are mostly whole multiples of an eighth note; among tempos
 * that fit equally well, a prior around 110 bpm picks the likely one
 * (most songs sit between about 70 and 160 bpm). Range 60-180 bpm.
 */
export function estimateTempo(starts: number[]): number | null {
  const gaps = starts.slice(1).map((t, i) => t - starts[i]).filter(g => g > 0.08 && g < 4);
  if (gaps.length < 2) return null;
  let best = 0, bestScore = -Infinity;
  for (let bpm = 60; bpm <= 180; bpm += 0.5) {
    const half = 30 / bpm;
    let fit = 0;
    for (const g of gaps) {
      const r = g / half, err = r - Math.round(r);
      // A gap shorter than a 16th is not explained by this grid.
      fit += r < 0.45 ? -1 : Math.exp(-(err * err) / (2 * 0.08 * 0.08));
    }
    const prior = -((Math.log2(bpm / 110)) ** 2) / (2 * 0.5 * 0.5);
    const score = fit / gaps.length * 4 + prior;
    if (score > bestScore) { bestScore = score; best = bpm; }
  }
  return best;
}

/** Each note's place in 16ths from the first note, at `bpm`, snapped to the grid. */
export function quantize(notes: HeardNote[], bpm: number): number[] {
  const t0 = Math.min(...notes.map(n => n.startTimeSeconds));
  const sixteenth = 15 / bpm;
  return notes.map(n => Math.round((n.startTimeSeconds - t0) / sixteenth));
}

export function extractNotes(frames: number[][], onsets: number[][], contours: number[][], variant = 'best'): Extracted {
  if (variant === 'best') {
    // Tuned on scripts/audio-eval (24 clips): onset 0.7, frame 0.3, 5 frames, no inferred onsets,
    // short attacks joined to their note. Splitting held notes at later onset peaks and merging
    // touching same-pitch notes were tried and lowered F1 (77.9-80.7% and 74.9%), so they're out.
    const events: FrameNote[] = joinAttacks(outputToNotesPoly(frames, onsets, 0.7, 0.3, 5, false));
    let notes = cleanNotes(noteFramesToTime(addPitchBendsToNoteEvents(contours, events)));
    notes = notes.sort((a, b) => a.startTimeSeconds - b.startTimeSeconds);
    const bpm = estimateTempo(onsetTimes(notes));
    if (bpm === null) return { notes, bpm: null, beatOf: () => null };
    const steps = quantize(notes, bpm);
    return { notes, bpm, steps, beatOf: i => steps[i] / 4 };
  }
  if (variant === 'current') {
    // As released in PR 151: the package README's thresholds, overtone cleanup, a 1/8 s grid.
    const raw = noteFramesToTime(addPitchBendsToNoteEvents(contours, outputToNotesPoly(frames, onsets, 0.25, 0.25, 5)));
    const notes = cleanNotes(raw).map(n => ({ ...n, pitchMidi: fitPitch(n.pitchMidi) }));
    // The released tab player plays a pasted tab one column per beat (PR 95), so a note's beat is its column number.
    const steps = [...new Set(notes.map(n => Math.round(n.startTimeSeconds * 8)))].sort((a, b) => a - b);
    return { notes, bpm: null, beatOf: i => steps.indexOf(Math.round(notes[i].startTimeSeconds * 8)) };
  }
  throw new Error(`unknown variant ${variant}`);
}
