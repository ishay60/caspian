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
// Classical guitars usually have 19 frets (https://equipboard.com/posts/how-many-frets-on-a-guitar): E2 to B5.
const MAX_FRET = 19;
const LOWEST = 40, HIGHEST = 64 + MAX_FRET;

/** Move a pitch by octaves into the guitar's range (E2 to B5). */
export function fitPitch(p: number): number {
  while (p < LOWEST) p += 12;
  while (p > HIGHEST) p -= 12;
  return p;
}

/** Octaves to move the whole tune by so the fewest notes fall outside the guitar (a flute line an octave
 *  up keeps its shape this way, instead of single notes folding down). */
export function octaveShift(pitches: number[]): number {
  let best = 0, bestOut = Infinity;
  for (const shift of [0, -12, 12, -24, 24]) {
    const out = pitches.filter(p => p + shift < LOWEST || p + shift > HIGHEST).length;
    if (out < bestOut) { best = shift; bestOut = out; }
  }
  // A few stray notes (a low rumble, a squeal) must not move a whole riff an octave: shift only when
  // that brings back at least a tenth of the notes.
  const out0 = pitches.filter(p => p < LOWEST || p > HIGHEST).length;
  return out0 - bestOut >= Math.max(2, pitches.length * 0.1) ? best : 0;
}

/** String index and fret for each pitch of a chord, highest pitch first, each on the free string with the lowest fret
 *  (first position and open strings, the easiest to play). */
export function placeChord(pitches: number[]): Map<number, number> {
  const power = powerChordShape(pitches);
  if (power) return power;
  // A power chord over an open bass note struck with it (Blitzkrieg's E pedal under A7 D9): the shape, plus the bass.
  const ps = [...new Set(pitches.map(fitPitch))].sort((a, b) => a - b);
  const upper = ps.length >= 3 ? powerChordShape(ps.slice(1)) : null;
  if (upper) {
    const bass = STRINGS.findIndex((open, s) => open === ps[0] && !upper.has(s));
    if (bass >= 0) return new Map([...upper, [bass, 0]]);
  }
  const out = new Map<number, number>(); // string index -> fret
  for (const p of [...new Set(pitches.map(fitPitch))].sort((a, b) => b - a)) {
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

/** A power chord (root and fifth, maybe the octave) in the shape players use: root on the E or A string (D too
 *  when the octave is played),
 *  fifth and octave two frets up on the next strings (the octave a fret further on the B string), with the root
 *  on the string that needs the lowest fret, for roots below G3. Riff tabs write them this way (for example One's chorus, G5 F#5 B5:
 *  https://www.skyminds.net/metallica/one.tab). Null for anything else. */
export function powerChordShape(pitches: number[]): Map<number, number> | null {
  const ps = [...new Set(pitches.map(fitPitch))].sort((a, b) => a - b);
  const root = ps[0];
  const steps = ps.map(p => p - root);
  // Only low in the neck (root below G3): higher up, a fifth is more likely two notes of a melody or chord.
  if (root >= 55 || ps.length < 2 || ps.length > 3 || steps[1] !== 7 || (ps.length === 3 && steps[2] !== 12)) return null;
  let best: Map<number, number> | null = null, bestFret = Infinity;
  // Two-note fifths go on the E or A string (the movable shape riffs use: Blitzkrieg's D5 is A5 D7, not open D);
  // with the octave on top, the D string too (Back In Black's open D5, x-x-0-2-3).
  for (const s of ps.length === 3 ? [5, 4, 3] : [5, 4]) { // E, A, D (index into STRINGS, high e first)
    const fret = root - STRINGS[s];
    if (fret < 0 || fret + 3 > MAX_FRET || fret >= bestFret) continue;
    const shape = new Map<number, number>([[s, fret], [s - 1, root + 7 - STRINGS[s - 1]]]);
    if (ps.length === 3) shape.set(s - 2, root + 12 - STRINGS[s - 2]);
    best = shape; bestFret = fret;
  }
  return best;
}

export interface TabOptions {
  /** Grid steps per second. */
  stepsPerSecond?: number;
  /** Grid steps per bar. */
  stepsPerBar?: number;
  /** Bars per staff line. */
  barsPerLine?: number;
  /** Each note's place in grid steps (16ths at the recording's tempo, see audioExtract), in place of its time. */
  steps?: number[];
}

/** Each column's step within its bar, in the order the tab writes them: what the player needs to keep the
 *  recording's timing (tabToAlphaTex `starts`). */
export function gridStarts(steps: number[], stepsPerBar = 16): number[] {
  return [...new Set(steps)].sort((a, b) => a - b).map(s => s % stepsPerBar);
}

/** A tab staff (or several) for the notes, one grid step per column group of 3 characters. */
export function notesToTab(notes: HeardNote[], opts: TabOptions = {}): string {
  const { stepsPerSecond = 8, stepsPerBar = 16, barsPerLine = 4, steps } = opts;
  if (notes.length === 0) return '';
  const shift = octaveShift(notes.map(n => n.pitchMidi));
  const byStep = new Map<number, number[]>();
  for (const [i, n] of notes.entries()) {
    const step = steps ? steps[i] : Math.round(n.startTimeSeconds * stepsPerSecond);
    (byStep.get(step) ?? byStep.set(step, []).get(step)!).push(n.pitchMidi + shift);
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
