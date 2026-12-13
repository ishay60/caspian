import type { ChordAnalysis, Key, KeyChange, Section } from '../types';
import { getChordFunction } from './chordColor';

/**
 * A short summary of a song for a teacher, read straight off the analysis
 * (no language model): its form, its keys, and the few things worth pointing
 * out, each with where it happens.
 */

/** One stretch of the form: a section, how many times it plays in a row, and its letter. */
export interface FormPart {
  name: string;
  /** Index of the first section of the stretch. */
  s: number;
  times: number;
  /** Sections with the same chords share a letter (A, B, ...). */
  letter: string;
}

/** A place on the sheet: a section and a chord in it. */
export interface Place {
  s: number;
  c: number;
  section: string;
  symbol: string;
}

export type DeviceId =
  | 'line_cliche' | 'tritone_sub' | 'key_cycle' | 'secondary_dominant' | 'borrowed' | 'deceptive' | 'diminished';

export interface Device {
  id: DeviceId;
  /** The Learn topic that explains it. */
  learn: string;
  /** How many times it happens. */
  count: number;
  /** A few of its chords as written ("A7 (V7/ii)", "C–B–Bb–A"). */
  examples: string[];
  /** The first place it happens in each section, in song order. */
  places: Place[];
}

export interface KeyMove {
  s: number;
  section: string;
  to: Key;
  relation: KeyChange['relation'];
}

export interface KeyVisit {
  s: number;
  c: number;
  section: string;
  key: Key;
  approach: string;
}

export interface TeacherNotes {
  form: FormPart[];
  /** True when some letter comes back after other music: the letters then say something. */
  repeats: boolean;
  moves: KeyMove[];
  visits: KeyVisit[];
  devices: Device[];
}

/** Most telling first: rarer, more specific devices before common colours. */
const ORDER: DeviceId[] = ['line_cliche', 'tritone_sub', 'key_cycle', 'secondary_dominant', 'borrowed', 'deceptive', 'diminished'];
const LEARN: Record<DeviceId, string> = {
  line_cliche: 'line_cliche', tritone_sub: 'tritone_sub', key_cycle: 'key_area',
  secondary_dominant: 'secondary_dominant', borrowed: 'borrowed', deceptive: 'deceptive', diminished: 'diminished',
};
/** At most this many devices: a summary, not the whole analysis. */
export const MAX_DEVICES = 5;
const MAX_EXAMPLES = 3;

function has(chord: ChordAnalysis, type: string): boolean {
  return chord.interpretations.some(i => i.type === type);
}

function detail(chord: ChordAnalysis, type: string): string | undefined {
  return chord.interpretations.find(i => i.type === type)?.detail;
}

/** Which device a chord shows, if any. A chord counts once, as its colour on the sheet says. */
function chordDevice(chord: ChordAnalysis): { id: DeviceId; example: string } | null {
  if (has(chord, 'tritone_substitution')) return { id: 'tritone_sub', example: chord.symbol };
  const fn = getChordFunction(chord);
  if (fn === 'secondary_dominant' && has(chord, 'secondary_dominant')) {
    const d = detail(chord, 'secondary_dominant');
    return { id: 'secondary_dominant', example: d ? `${chord.symbol} (${d})` : chord.symbol };
  }
  if (fn === 'borrowed') {
    return { id: 'borrowed', example: chord.roman_numeral ? `${chord.symbol} (${chord.roman_numeral})` : chord.symbol };
  }
  if (fn === 'deceptive') return { id: 'deceptive', example: chord.symbol };
  if (fn === 'diminished') return { id: 'diminished', example: chord.symbol };
  return null;
}

function signature(section: Section): string {
  return section.chords.map(c => c.symbol).join(' ');
}

export function buildTeacherNotes(sections: Section[], songKey: Key | null): TeacherNotes {
  // Form: letters by chord sequence, so a verse and a chorus on the same chords share one.
  const letters = new Map<string, string>();
  const form: FormPart[] = [];
  sections.forEach((section, s) => {
    if (section.chords.length === 0) return;
    const sig = signature(section);
    if (!letters.has(sig)) letters.set(sig, String.fromCharCode(65 + Math.min(letters.size, 25)));
    const letter = letters.get(sig)!;
    const last = form[form.length - 1];
    if (last && last.name === section.name && last.letter === letter) last.times++;
    else form.push({ name: section.name, s, times: 1, letter });
  });
  const counted = new Map<string, number>();
  for (const part of form) counted.set(part.letter, (counted.get(part.letter) ?? 0) + 1);
  const repeats = [...counted.values()].some(n => n > 1);

  // Keys: modulations, then short visits to other keys.
  const moves: KeyMove[] = [];
  const visits: KeyVisit[] = [];
  sections.forEach((section, s) => {
    if (section.key_change && section.key) {
      moves.push({ s, section: section.name, to: section.key, relation: section.key_change.relation });
    }
    for (const area of section.key_areas ?? []) {
      const home = section.key ?? songKey;
      if (home && area.key.root === home.root && area.key.mode === home.mode) continue;
      visits.push({ s, c: area.start, section: section.name, key: area.key, approach: area.approach });
    }
  });

  // Devices.
  const found = new Map<DeviceId, Device>();
  const add = (id: DeviceId, example: string, place: Place) => {
    let d = found.get(id);
    if (!d) found.set(id, d = { id, learn: LEARN[id], count: 0, examples: [], places: [] });
    d.count++;
    if (!d.examples.includes(example) && d.examples.length < MAX_EXAMPLES) d.examples.push(example);
    if (!d.places.some(p => p.s === place.s)) d.places.push(place);
  };
  sections.forEach((section, s) => {
    section.chords.forEach((chord, c) => {
      const dev = chordDevice(chord);
      if (dev) add(dev.id, dev.example, { s, c, section: section.name, symbol: chord.symbol });
    });
    for (const lc of section.line_cliches ?? []) {
      const c = Math.max(0, Math.min(lc.start_position, section.chords.length - 1));
      add('line_cliche', `${lc.chord_symbols.join(' ')} (${lc.notes.join('–')})`, { s, c, section: section.name, symbol: section.chords[c]?.symbol ?? '' });
    }
    if (section.key_cycle) {
      add('key_cycle', section.key_cycle.keys.join(' – '), { s, c: 0, section: section.name, symbol: section.chords[0]?.symbol ?? '' });
    }
  });
  const devices = ORDER.flatMap(id => (found.has(id) ? [found.get(id)!] : [])).slice(0, MAX_DEVICES);

  return { form, repeats, moves, visits, devices };
}
