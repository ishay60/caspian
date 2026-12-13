/**
 * Notes heard in a recording, written as a guitar tab Caspian can read.
 *
 * Basic Pitch (Spotify, Apache-2.0, https://github.com/spotify/basic-pitch-ts)
 * returns notes with start, length, MIDI pitch and loudness. It also picks up
 * overtones of real notes as extra quiet notes an octave or a twelfth higher
 * (tested 13 Dec 2026: a C chord came back with an extra G5). cleanNotes drops
 * those; notesToTab places what is left on a standard-tuned guitar
 * (E2 A2 D3 G3 B3 E4, https://en.wikipedia.org/wiki/Guitar_tunings) on a
 * time grid, so the tab reader's spacing timing keeps the rhythm roughly.
 */

export interface HeardNote {
  startTimeSeconds: number;
  durationSeconds: number;
  pitchMidi: number;
  amplitude: number;
}

/** Overtone intervals: octave, octave + fifth, two octaves. */
const OVERTONES = [12, 19, 24];

/** Drop overtones (a clearly quieter note 12/19/24 semitones above a sounding note) and very quiet notes.
 *  A note as loud as the one below it is kept: players double notes in octaves. */
export function cleanNotes(notes: HeardNote[], minAmplitude = 0.15): HeardNote[] {
  const loud = notes.filter(n => n.amplitude >= minAmplitude && n.durationSeconds > 0.04);
  return loud.filter(n => !loud.some(m =>
    m !== n &&
    OVERTONES.includes(n.pitchMidi - m.pitchMidi) &&
    n.amplitude < m.amplitude * 0.8 &&
    m.startTimeSeconds < n.startTimeSeconds + n.durationSeconds &&
    n.startTimeSeconds < m.startTimeSeconds + m.durationSeconds,
  )).sort((a, b) => a.startTimeSeconds - b.startTimeSeconds || b.pitchMidi - a.pitchMidi);
}

const STRINGS = [64, 59, 55, 50, 45, 40]; // high e first, as a tab draws them
const NAMES = ['e', 'B', 'G', 'D', 'A', 'E'];
const MAX_FRET = 15;

/** Move a pitch by octaves into the guitar's range (E2 to G5). */
function inRange(p: number): number {
  while (p < 40) p += 12;
  while (p > 40 + 39) p -= 12;
  return p;
}

/** String index and fret for each pitch of a chord, highest pitch first, each on the free string with the lowest fret
 *  (first position and open strings, the easiest to play). */
export function placeChord(pitches: number[]): Map<number, number> {
  const out = new Map<number, number>(); // string index -> fret
  for (const p of [...new Set(pitches.map(inRange))].sort((a, b) => b - a)) {
    let best: [number, number] | null = null;
    for (let s = 0; s < STRINGS.length; s++) {
      const fret = p - STRINGS[s];
      if (fret < 0 || fret > MAX_FRET || out.has(s)) continue;
      if (!best || fret < best[1]) best = [s, fret];
    }
    if (best) out.set(best[0], best[1]);
  }
  return out;
}

export interface TabOptions {
  /** Grid steps per second. */
  stepsPerSecond?: number;
  /** Grid steps per bar. */
  stepsPerBar?: number;
  /** Bars per staff line. */
  barsPerLine?: number;
}

/** A tab staff (or several) for the notes, one grid step per column group of 3 characters. */
export function notesToTab(notes: HeardNote[], opts: TabOptions = {}): string {
  const { stepsPerSecond = 8, stepsPerBar = 16, barsPerLine = 4 } = opts;
  if (notes.length === 0) return '';
  const byStep = new Map<number, number[]>();
  for (const n of notes) {
    const step = Math.round(n.startTimeSeconds * stepsPerSecond);
    (byStep.get(step) ?? byStep.set(step, []).get(step)!).push(n.pitchMidi);
  }
  const lastStep = Math.max(...byStep.keys());
  const bars = Math.floor(lastStep / stepsPerBar) + 1;
  const cells: string[][] = STRINGS.map(() => []);
  for (let step = 0; step < bars * stepsPerBar; step++) {
    const placed = byStep.has(step) ? placeChord(byStep.get(step)!) : new Map<number, number>();
    for (let s = 0; s < STRINGS.length; s++) {
      const f = placed.get(s);
      cells[s].push(f === undefined ? '---' : String(f).padEnd(3, '-'));
    }
  }
  const staves: string[] = [];
  for (let b0 = 0; b0 < bars; b0 += barsPerLine) {
    const lines = STRINGS.map((_, s) => {
      let line = `${NAMES[s]}|`;
      for (let b = b0; b < Math.min(bars, b0 + barsPerLine); b++) {
        line += '-' + cells[s].slice(b * stepsPerBar, (b + 1) * stepsPerBar).join('') + '|';
      }
      return line;
    });
    staves.push(lines.join('\n'));
  }
  return staves.join('\n\n');
}
