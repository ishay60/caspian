/**
 * Turn an audio file into notes, entirely in the browser (beta).
 *
 * The audio is decoded and resampled with the Web Audio API and read by
 * Spotify's Basic Pitch model (Apache-2.0, https://github.com/spotify/basic-pitch-ts)
 * running in TensorFlow.js. Nothing is uploaded: the model files come from
 * Caspian's own /basic-pitch/ folder. Loaded on demand, so the main bundle
 * doesn't carry TensorFlow.js.
 */

import type { HeardNote } from './audioNotes';
import { extractNotes, frameLoudness } from './audioExtract';

/** Basic Pitch reads 22,050 Hz mono audio. */
const SAMPLE_RATE = 22050;
/** Longest clip read, in seconds: the model runs on the phone's CPU or GPU. */
export const MAX_SECONDS = 60;

async function toMono22k(file: Blob): Promise<{ buffer: AudioBuffer; seconds: number; cut: boolean }> {
  const bytes = await file.arrayBuffer();
  const Ctx = window.AudioContext ?? (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
  const ctx = new Ctx();
  const decoded = await ctx.decodeAudioData(bytes);
  void ctx.close();
  const seconds = Math.min(decoded.duration, MAX_SECONDS);
  const offline = new OfflineAudioContext(1, Math.ceil(seconds * SAMPLE_RATE), SAMPLE_RATE);
  const src = offline.createBufferSource();
  src.buffer = decoded;
  src.connect(offline.destination);
  src.start(0, 0, seconds);
  return { buffer: await offline.startRendering(), seconds, cut: decoded.duration > MAX_SECONDS };
}

export interface Transcription {
  notes: HeardNote[];
  /** Tempo found from the note starts, or null when there are too few notes. */
  bpm: number | null;
  /** Each note's place in 16ths from the first note, at that tempo. */
  steps?: number[];
  seconds: number;
  cut: boolean;
}

export async function transcribeAudio(file: Blob, onProgress: (pct: number) => void): Promise<Transcription> {
  const { buffer, seconds, cut } = await toMono22k(file);
  const bp = await import('@spotify/basic-pitch');
  const model = new bp.BasicPitch(`${import.meta.env.BASE_URL}basic-pitch/model.json`);
  const frames: number[][] = [];
  const onsets: number[][] = [];
  const contours: number[][] = [];
  await model.evaluateModel(
    buffer,
    (f, o, c) => { frames.push(...f); onsets.push(...o); contours.push(...c); },
    p => onProgress(Math.round(p * 100)),
  );
  // Thresholds, attack joining and tempo from scripts/audio-eval (see audioExtract).
  // Loudness per model frame: a smooth repeat of the same note shows as a dip (see splitAtDips).
  const { notes, bpm, steps } = extractNotes(frames, onsets, contours, 'best', frameLoudness(buffer.getChannelData(0)));
  return { notes, bpm, steps, seconds, cut };
}
