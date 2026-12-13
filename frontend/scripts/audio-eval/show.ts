/**
 * Print what the app would make of each clip (notes, tempo, tab), from the cached model output.
 * Usage: npx tsx scripts/audio-eval/show.ts /tmp/real [variant]
 */
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { extractNotes, frameLoudness } from '../../src/lib/audioExtract';
import { notesToTab } from '../../src/lib/audioNotes';
import { readWav } from './wav';

const NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
const name = (m: number) => NAMES[m % 12] + (Math.floor(m / 12) - 1);
const [dir, variant = 'best', only] = process.argv.slice(2);
for (const f of readdirSync(dir).filter(f => f.endsWith('.model.json')).sort()) {
  if (only && !f.includes(only)) continue;
  const base = f.replace('.model.json', '');
  const { frames, onsets, contours } = JSON.parse(readFileSync(join(dir, f), 'utf8'));
  const ex = extractNotes(frames, onsets, contours, variant, frameLoudness(readWav(join(dir, base + '.wav'))));
  console.log(`\n== ${base}: ${ex.notes.length} notes, bpm ${ex.bpm}`);
  console.log(ex.notes.map((n, i) => `${n.startTimeSeconds.toFixed(2)}:${name(n.pitchMidi)}${ex.steps ? '@' + ex.steps[i] : ''}`).join(' '));
  console.log(notesToTab(ex.notes, { steps: ex.steps }));
}
