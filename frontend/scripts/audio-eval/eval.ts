/**
 * Score the recording-to-notes pipeline on the test set made by make_clips.py.
 * Usage: npx tsx scripts/audio-eval/eval.ts /tmp/clips   (after infer.ts)
 *
 * Note matching follows the usual transcription rule (mir_eval): a detected
 * note counts when its pitch is exact and its onset is within 50 ms of an
 * unmatched true note (https://craffel.github.io/mir_eval/#module-mir_eval.transcription).
 * "Octave errors" are leftover detections an octave off a leftover true note.
 * "Rhythm" is the share of matched notes that the tab plays at the right
 * moment: the note's place on the tab's grid, at the tab's tempo, within half
 * a 16th note of the true onset. A tempo found at half or double speed plays
 * the same, so it counts as right for rhythm (and is listed apart for tempo).
 */
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { extractNotes, frameLoudness, type Extracted } from '../../src/lib/audioExtract';
import { readWav } from './wav';

interface Truth { onset: number; pitch: number; beat: number; part: string }
interface Detected { startTimeSeconds: number; pitchMidi: number }

function match(det: Detected[], truth: Truth[], tol = 0.05) {
  const used = new Set<number>(); const pairs: [number, number][] = [];
  det.forEach((d, i) => {
    let best = -1, bestDt = tol + 1e-9;
    truth.forEach((t, j) => { if (!used.has(j) && t.pitch === d.pitchMidi && Math.abs(t.onset - d.startTimeSeconds) <= bestDt) { best = j; bestDt = Math.abs(t.onset - d.startTimeSeconds); } });
    if (best >= 0) { used.add(best); pairs.push([i, best]); }
  });
  const matchedDet = new Set(pairs.map(p => p[0]));
  const freeDet = det.filter((_, i) => !matchedDet.has(i)), freeTruth = truth.filter((_, j) => !used.has(j));
  const octave = freeDet.filter(d => freeTruth.some(t => Math.abs(t.pitch - d.pitchMidi) % 12 === 0 && t.pitch !== d.pitchMidi && Math.abs(t.onset - d.startTimeSeconds) <= tol)).length;
  return { tp: pairs.length, fp: det.length - pairs.length, fn: truth.length - pairs.length, octave, pairs };
}

const dir = process.argv[2];
const variant = process.argv[3] ?? 'current';
const tot = { tp: 0, fp: 0, fn: 0, octave: 0, mel: 0, melN: 0, rhythmOk: 0, rhythmN: 0, tempoOk: 0, tempoOct: 0, clips: 0, tp100: 0, det: 0, truthN: 0 };
const rows: string[] = [];
for (const f of readdirSync(dir).filter(f => f.endsWith('.model.json')).sort()) {
  const name = f.replace('.model.json', '');
  const truth = JSON.parse(readFileSync(join(dir, name + '.json'), 'utf8'));
  const { frames, onsets, contours } = JSON.parse(readFileSync(join(dir, f), 'utf8'));
  const loud = frameLoudness(readWav(join(dir, name + '.wav')));
  const ex: Extracted = extractNotes(frames, onsets, contours, variant, loud);
  const m = match(ex.notes, truth.notes);
  const melody = truth.notes.filter((t: Truth) => t.part === 'melody');
  const mm = match(ex.notes, melody);
  // Rhythm: beats of the matched notes as the tab plays them, relative to the first true note.
  const playBpm = ex.bpm ?? 90; // the released player plays a pasted tab at 90 bpm, one column a beat
  const firstTrue = Math.min(...truth.notes.map((t: Truth) => t.onset));
  const sixteenth = 15 / truth.bpm;
  for (const [i, j] of m.pairs) {
    const beat = ex.beatOf(i);
    tot.rhythmN++;
    if (beat === null) continue;
    const played = firstTrue + beat * 60 / playBpm;
    if (Math.abs(played - truth.notes[j].onset) <= sixteenth / 2 + 1e-9) tot.rhythmOk++;
  }
  const ratio = ex.bpm === null ? 0 : ex.bpm / truth.bpm;
  const tempoOk = Math.abs(ratio - 1) <= 0.04;
  const tempoOct = [0.5, 2].some(r => Math.abs(ratio / r - 1) <= 0.04);
  tot.tempoOk += tempoOk ? 1 : 0; tot.tempoOct += tempoOct ? 1 : 0; tot.clips++;
  for (const [i, j] of match(ex.notes, truth.notes, 0.1).pairs) { void i; void j; tot.tp100++; }
  tot.det += ex.notes.length; tot.truthN += truth.notes.length;
  tot.tp += m.tp; tot.fp += m.fp; tot.fn += m.fn; tot.octave += m.octave; tot.mel += mm.tp; tot.melN += melody.length;
  const p = m.tp / Math.max(1, m.tp + m.fp), r = m.tp / Math.max(1, m.tp + m.fn);
  rows.push(`${name.padEnd(30)} P ${p.toFixed(2)} R ${r.toFixed(2)} F1 ${(2 * p * r / Math.max(1e-9, p + r)).toFixed(2)} oct ${m.octave} bpm ${ex.bpm ?? '-'}/${truth.bpm}`);
}
const P = tot.tp / (tot.tp + tot.fp), R = tot.tp / (tot.tp + tot.fn);
console.log(rows.join('\n'));
const P100 = tot.tp100 / tot.det, R100 = tot.tp100 / tot.truthN;
console.log(`\n[${variant}] notes: precision ${(P * 100).toFixed(1)}%  recall ${(R * 100).toFixed(1)}%  F1 ${(200 * P * R / (P + R)).toFixed(1)}%  | melody recall ${(100 * tot.mel / tot.melN).toFixed(1)}%  | octave errors ${tot.octave}  | rhythm ${(100 * tot.rhythmOk / Math.max(1, tot.rhythmN)).toFixed(1)}% of matched notes played on time  | tempo right ${tot.tempoOk}/${tot.clips} (+${tot.tempoOct} at half/double)  | F1 at ±100 ms ${(200 * P100 * R100 / (P100 + R100)).toFixed(1)}%`);
