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
  /** A few of its chords as written ("A7 (V7/ii)", "G/D → Am"), with the key
   * they are heard in when that is not the section's ("G (bVII)" in A major). */
  examples: Example[];
  /** The first place it happens in each section, in song order. */
  places: Place[];
}

export interface Example {
  text: string;
  key?: Key;
}

export interface KeyMove {
  s: number;
  section: string;
  to: Key;
  relation: KeyChange['relation'];
  /** The move goes back to the song's own key. */
  home: boolean;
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

/** "A4" on a sheet means Asus4: say so. */
export function displaySymbol(symbol: string): string {
  return symbol.replace(/^([A-G][#b]?)4(?=$|\/)/, '$1sus4');
}

const sameKey = (a: Key, b: Key) => a.root === b.root && a.mode === b.mode;
const MODE_NAME: Record<string, string> = {
  mixolydian: 'Mixolydian', dorian: 'Dorian', phrygian: 'Phrygian', phrygian_dominant: 'Phrygian Dominant',
};

/** Which device a chord shows, if any. A chord counts once, as its colour on the sheet says. */
function chordDevice(
  chord: ChordAnalysis, next: ChordAnalysis | undefined, sectionKey: Key | null, songKey: Key | null,
  modalColor?: string | null,
): { id: DeviceId; example: Example } | null {
  const sym = displaySymbol(chord.symbol);
  // A chord heard in another key than the song's is named in that key: a key area
  // inside the section, or the section's own key after a modulation ("G (bVII) in
  // A major" in Something's bridge, whose numerals are in A).
  const inArea = chord.local_key && sectionKey && !sameKey(chord.local_key, sectionKey) ? chord.local_key : undefined;
  const inSection = sectionKey && songKey && !sameKey(sectionKey, songKey) ? sectionKey : undefined;
  const local = inArea ?? inSection;
  const numeral = (inArea && chord.local_numeral) || chord.roman_numeral;
  if (has(chord, 'tritone_substitution')) return { id: 'tritone_sub', example: { text: sym, key: local } };
  const fn = getChordFunction(chord);
  if (fn === 'secondary_dominant' && has(chord, 'secondary_dominant')) {
    const d = detail(chord, 'secondary_dominant');
    return { id: 'secondary_dominant', example: { text: d ? `${sym} (${d})` : sym, key: local } };
  }
  if (fn === 'borrowed') {
    // In a song with a Mixolydian or Dorian feel, the mode's own chord (bVII, major IV)
    // is that feel, already named next to the key: not a borrowed chord to point out.
    const mode = modalColor ? MODE_NAME[modalColor] : undefined;
    if (mode && chord.interpretations.some(i => i.type === 'borrowed' && i.detail.endsWith(` ${mode}`))) return null;
    return { id: 'borrowed', example: { text: numeral ? `${sym} (${numeral})` : sym, key: local } };
  }
  if (fn === 'deceptive') {
    // The surprise is where it lands: show the arrival too.
    return { id: 'deceptive', example: { text: next ? `${sym} → ${displaySymbol(next.symbol)}` : sym, key: local } };
  }
  if (fn === 'diminished') return { id: 'diminished', example: { text: sym, key: local } };
  return null;
}

/** Share of chords two sections have in common, in order (1 = the same). */
function likeness(a0: string[], b0: string[]): number {
  // A chord held over two bars is one chord, and a section written out with an
  // extra bar or a turnaround is still the same section.
  const collapse = (x: string[]) => x.filter((c, i) => c !== x[i - 1]);
  const a = collapse(a0), b = collapse(b0);
  if (a.length === 0 || b.length === 0) return 0;
  const dp = Array.from({ length: a.length + 1 }, () => new Array<number>(b.length + 1).fill(0));
  for (let i = 1; i <= a.length; i++) {
    for (let j = 1; j <= b.length; j++) {
      dp[i][j] = a[i - 1] === b[j - 1] ? dp[i - 1][j - 1] + 1 : Math.max(dp[i - 1][j], dp[i][j - 1]);
    }
  }
  const common = dp[a.length][b.length];
  // One is the other with chords added (Middle 8 with a two-bar tag): the same part.
  if (common === Math.min(a.length, b.length) && common >= 4) return 1;
  return (2 * common) / (a.length + b.length);
}

/** True when one list of chords appears, in order, inside the other (repeats collapsed). */
function contains(a0: string[], b0: string[]): boolean {
  const collapse = (x: string[]) => x.filter((c, i) => c !== x[i - 1]);
  const [short, long] = [collapse(a0), collapse(b0)].sort((x, y) => x.length - y.length);
  if (short.length === 0) return false;
  let i = 0;
  for (const c of long) if (c === short[i]) i++;
  return i === short.length;
}

/** Sections this alike get the same letter: a verse with one chord changed is still A. */
export const SAME_LETTER = 0.8;

export function buildTeacherNotes(
  sections: Section[], songKey: Key | null, modalColor?: string | null,
): TeacherNotes {
  // Form: letters by chords, so a verse and a chorus on (nearly) the same chords share one.
  const groups: { chords: string[]; letter: string; names: string[]; members: string[][] }[] = [];
  const form: FormPart[] = [];
  const label = (n: string) => n.trim().toLowerCase().replace(/\s*\d+$/, '');
  sections.forEach((section, s) => {
    if (section.chords.length === 0) return;
    const chords = section.chords.map(c => c.symbol);
    // A part named like an earlier one, whose chords hold that one's (or the other way round), is that
    // part again, however short one of them is (a two-chord "Middle 8" sketch, then the full Middle 8).
    let group = label(section.name)
      ? groups.find(g => g.names.includes(label(section.name)) && g.members.some(m => contains(m, chords)))
      : undefined;
    group ??= groups.find(g => likeness(g.chords, chords) >= SAME_LETTER);
    if (!group) groups.push(group = { chords, letter: String.fromCharCode(65 + Math.min(groups.length, 25)), names: [], members: [] });
    if (label(section.name)) group.names.push(label(section.name));
    group.members.push(chords);
    const letter = group.letter;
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
      moves.push({
        s, section: section.name, to: section.key, relation: section.key_change.relation,
        home: !!songKey && sameKey(section.key, songKey),
      });
    }
    for (const area of section.key_areas ?? []) {
      const home = section.key ?? songKey;
      if (home && sameKey(area.key, home)) continue;
      visits.push({ s, c: area.start, section: section.name, key: area.key, approach: area.approach });
    }
  });

  // Devices.
  const found = new Map<DeviceId, Device>();
  const add = (id: DeviceId, example: Example, place: Place) => {
    let d = found.get(id);
    if (!d) found.set(id, d = { id, learn: LEARN[id], count: 0, examples: [], places: [] });
    d.count++;
    const seen = d.examples.some(e => e.text === example.text && e.key?.root === example.key?.root);
    if (!seen && d.examples.length < MAX_EXAMPLES) d.examples.push(example);
    if (!d.places.some(p => p.s === place.s)) d.places.push(place);
  };
  sections.forEach((section, s) => {
    const home = section.key ?? songKey;
    section.chords.forEach((chord, c) => {
      const dev = chordDevice(chord, section.chords[c + 1] ?? sections[s + 1]?.chords[0], home, songKey, modalColor);
      if (dev) add(dev.id, dev.example, { s, c, section: section.name, symbol: chord.symbol });
    });
    for (const lc of section.line_cliches ?? []) {
      const c = Math.max(0, Math.min(lc.start_position, section.chords.length - 1));
      add('line_cliche', { text: `${lc.chord_symbols.map(displaySymbol).join(' ')} (${lc.notes.join('–')})` }, { s, c, section: section.name, symbol: section.chords[c]?.symbol ?? '' });
    }
    if (section.key_cycle) {
      add('key_cycle', { text: section.key_cycle.keys.join(' – ') }, { s, c: 0, section: section.name, symbol: section.chords[0]?.symbol ?? '' });
    }
  });
  const devices = ORDER.flatMap(id => (found.has(id) ? [found.get(id)!] : [])).slice(0, MAX_DEVICES);

  return { form, repeats, moves, visits, devices };
}
