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
 * (most songs sit between about 70 and 160 bpm). Range 60-180 bpm, reported as 60-150.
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
  // Above 150 the eighth-note grid is the same as a sixteenth-note grid at half the tempo, which is how
  // rock riffs are usually written (Back In Black: 91 bpm with 16th-note runs, guitarworld.com lesson);
  // a real recording of it came out at 180 (13 Dec 2026).
  return best > 150 ? best / 2 : best;
}

/** Each note's place in 16ths from the first note, at `bpm`, snapped to the grid. */
export function quantize(notes: HeardNote[], bpm: number): number[] {
  const t0 = Math.min(...notes.map(n => n.startTimeSeconds));
  const sixteenth = 15 / bpm;
  return notes.map(n => Math.round((n.startTimeSeconds - t0) / sixteenth));
}

/**
 * Move each note's start back to where its pitch first sounds in the frame
 * activations: a slow attack (flute, bowed, voice) reaches the onset peak
 * some frames after the note is heard. At most `maxBack` frames, and never
 * into the end of an earlier note of the same pitch.
 */
/** Model frames a second (Basic Pitch: 22050 Hz audio, hop 256). */
const FPS = 22050 / 256;

export function backtrackStarts(notes: FrameNote[], frames: number[][], thresh = 0.4, maxBack = 6, useTypical = true): FrameNote[] {
  const MIDI_OFFSET = 21;
  const ends = new Map<number, number[]>();
  for (const n of notes) (ends.get(n.pitchMidi) ?? ends.set(n.pitchMidi, []).get(n.pitchMidi)!).push(n.startFrame + n.durationFrames);
  const blocked: boolean[] = [];
  const leads = notes.map((n, i) => {
    const col = n.pitchMidi - MIDI_OFFSET;
    const before = (ends.get(n.pitchMidi) ?? []).filter(e => e <= n.startFrame);
    const floor = Math.max(0, ...before);
    // A repeated note right after the same pitch: the activation never dips, so its attack can't be seen.
    blocked[i] = before.length > 0 && n.startFrame - floor <= 1;
    let s = n.startFrame;
    while (s - 1 >= Math.max(floor, n.startFrame - maxBack) && (frames[s - 1]?.[col] ?? 0) >= thresh) s--;
    return n.startFrame - s;
  });
  // Those get the lag the other notes showed (the same instrument attacks the same way).
  const seen = leads.filter((l, i) => !blocked[i] && l > 0).sort((a, b) => a - b);
  const typical = useTypical && seen.length >= 3 ? seen[Math.floor(seen.length / 2)] : 0;
  return notes.map((n, i) => {
    const lead = blocked[i] ? typical : leads[i];
    return lead === 0 ? n : { ...n, startFrame: n.startFrame - lead, durationFrames: n.durationFrames + lead };
  });
}

/** Loudness (RMS) of the audio per model frame (256 samples at 22,050 Hz), lined up with Basic Pitch's frames. */
export function frameLoudness(samples: Float32Array, hop = 256): number[] {
  const out: number[] = [];
  for (let i = 0; i < samples.length; i += hop) {
    let s = 0;
    const end = Math.min(samples.length, i + hop);
    for (let j = i; j < end; j++) s += samples[j] * samples[j];
    out.push(Math.sqrt(s / Math.max(1, end - i)));
  }
  return out;
}

/**
 * Split a note where the sound dips and swells again: the same pitch played twice
 * smoothly (a breath or a re-bowed note) can show no new onset in the model, but the
 * loudness falls in between. A dip counts when it drops below `ratio` of the louder
 * level on both sides and each part is at least `minPart` frames (~70 ms) long.
 */
export function splitAtDips(notes: FrameNote[], loud: number[], onsets: number[][], ratio = 0.3, onsetMin = 0.5, minPart = 6, look = 15, minHead = 12): FrameNote[] {
  const out: FrameNote[] = [];
  for (const n of notes) {
    let start = n.startFrame;
    const end = n.startFrame + n.durationFrames;
    for (let f = start + minPart; f < end - minPart; f++) {
      const v = loud[f] ?? 0;
      if (v > (loud[f - 1] ?? 0) || v > (loud[f + 1] ?? 0)) continue; // a local low
      let before = 0, after = 0;
      for (let k = Math.max(start, f - look); k < f; k++) before = Math.max(before, loud[k] ?? 0);
      for (let k = f + 1; k <= Math.min(end - 1, f + look); k++) after = Math.max(after, loud[k] ?? 0);
      // ...and the model hears this pitch start again just after (its onset rises above `onsetMin`).
      let reOnset = 0;
      for (let k = f; k <= Math.min(end - 1, f + 10); k++) reOnset = Math.max(reOnset, onsets[k]?.[n.pitchMidi - 21] ?? 0);
      if (v < ratio * Math.min(before, after) && reOnset >= onsetMin) {
        // A short piece before the dip is the last note's fading tail, not a note: drop it.
        if (f - start >= minHead) out.push({ ...n, startFrame: start, durationFrames: f - start });
        start = f + 1;
        f += minPart;
      }
    }
    if (start === n.startFrame) out.push(n);
    // A short piece after the last dip is the gap before the next note: drop it too.
    else if (end - start >= minHead) out.push({ ...n, startFrame: start, durationFrames: end - start });
  }
  return out;
}

/**
 * Drop faint blips: a note much quieter than the clip's typical note (under `ratio` of the median
 * loudness) and short (under `maxSeconds`). Distorted or bright guitar makes Basic Pitch report
 * such blips high above the real notes (tested on real riffs 13 Dec 2026: amplitude 0.3-0.48 and
 * under 0.16 s, against 0.64-0.9 for the played notes), and they pull the tab an octave off.
 */
export function dropFaint<T extends HeardNote>(notes: T[], ratio = 0.6, maxSeconds = 0.2, cover = true): T[] {
  if (notes.length < 8) return notes;
  const amps = notes.map(n => n.amplitude).sort((a, b) => a - b);
  const median = amps[Math.floor(amps.length / 2)];
  const end = (n: HeardNote) => n.startTimeSeconds + n.durationSeconds;
  // A faint note heard while a much louder one sounds is a blip of it, however long.
  const underLouder = (n: HeardNote) => notes.some(m => m !== n && m.amplitude * ratio > n.amplitude &&
    m.startTimeSeconds < end(n) && n.startTimeSeconds < end(m));
  return notes.filter(n => !(n.amplitude < median * ratio && (n.durationSeconds < maxSeconds || (cover && underLouder(n)))));
}

export function extractNotes(frames: number[][], onsets: number[][], contours: number[][], variant = 'best', loud?: number[]): Extracted {
  if (variant === 'best' || variant === 'pr167' || variant === 'pr181' || variant === 'pr191' || variant === 'nofaint' || variant.startsWith('faint') || variant.startsWith('bt') || variant.startsWith('dip')) {
    // Tuned on scripts/audio-eval (24 clips): onset 0.7, frame 0.3, 5 frames, no inferred onsets,
    // short attacks joined to their note. Splitting held notes at later onset peaks and merging
    // touching same-pitch notes were tried and lowered F1 (77.9-80.7% and 74.9%), so they're out.
    let events: FrameNote[] = joinAttacks(outputToNotesPoly(frames, onsets, 0.7, 0.3, 5, false));
    // 'pr167': released in PR 167 (start = onset peak); 'pr181': + attack backtracking; 'dip:ratio' tries dip settings.
    if (loud && !['pr167', 'pr181'].includes(variant) && !variant.startsWith('bt')) {
      const [, r, o, h] = variant.startsWith('dip') ? variant.split(':').map(Number) : [0, 0.3, 0.5, 12];
      events = splitAtDips(events, loud, onsets, r, o, 6, 15, h || 12);
    }
    const [, th, mb, q] = variant.startsWith('bt') ? variant.split(':') : [];
    const early = variant === 'pr167' ? events : backtrackStarts(events, frames, Number(th ?? 0.4), Number(mb ?? 6), q !== 'notyp');
    // Tempo and grid from the onset peaks (steadier), note times from where each note is first heard.
    const timed = noteFramesToTime(addPitchBendsToNoteEvents(contours, events)).map((n, i) => ({
      ...n, heardAt: n.startTimeSeconds - (events[i].startFrame - early[i].startFrame) / FPS,
    }));
    const cleaned = cleanNotes(timed) as typeof timed;
    // 'faint:ratio:seconds:cover' tries other dropFaint settings; 'pr*' and 'nofaint' leave it out.
    const [, fr, fs, fc] = variant.startsWith('faint') ? variant.split(':') : [];
    const kept = variant.startsWith('pr') || variant === 'nofaint' ? cleaned
      : dropFaint(cleaned, fr ? Number(fr) : undefined, fs ? Number(fs) : undefined, fc ? fc === '1' : undefined);
    const peaks = kept.map(n => ({ ...n }));
    const notes: HeardNote[] = kept.map(({ heardAt, ...n }) => ({ ...n, startTimeSeconds: heardAt }));
    const gridFrom = peaks;
    const bpm = estimateTempo(onsetTimes(gridFrom));
    if (bpm === null) return { notes, bpm: null, beatOf: () => null };
    const steps = quantize(gridFrom, bpm);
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
