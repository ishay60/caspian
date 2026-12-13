import { expect, test } from 'vitest';
import { buildTeacherNotes, displaySymbol } from './teacherNotes';
import type { ChordAnalysis, Key, Section } from '../types';

const key: Key = { root_name: 'C', root: 0, mode: 'major', scale_pitches: [0, 2, 4, 5, 7, 9, 11] };
function chord(symbol: string, extra: Partial<ChordAnalysis> = {}): ChordAnalysis {
  return {
    symbol, root_name: symbol[0], root: 0, quality: 'major', bass_name: symbol[0], bass: 0, pitches: [],
    is_inverted: false, roman_numeral: '', is_diatonic: true, diatonic_in_scales: [], interpretations: [],
    bass_motion_from_previous: null, common_tones_with_previous: [], common_tones_with_next: [],
    deceptive_resolution: null, secondary_dominant: null, ...extra,
  };
}
const secDom = (symbol: string, d: string) =>
  chord(symbol, { is_diatonic: false, secondary_dominant: d, interpretations: [{ type: 'secondary_dominant', detail: d, confidence: 0.9 }] });
const borrowed = (symbol: string, rn: string) =>
  chord(symbol, { is_diatonic: false, roman_numeral: rn, interpretations: [{ type: 'borrowed', detail: 'Borrowed from C Natural Minor', confidence: 0.8 }] });

const verse: Section = { name: 'Verse', chords: [chord('C'), secDom('A7', 'V7/ii'), chord('Dm'), chord('G')] };
const chorus: Section = { name: 'Chorus', chords: [chord('F'), borrowed('Fm', 'iv'), chord('C')] };

test('form letters follow the chords; repeats in a row are counted', () => {
  const n = buildTeacherNotes([verse, verse, chorus, { ...verse }, chorus], key);
  expect(n.form.map(p => `${p.name}${p.letter}${p.times}`)).toEqual(['VerseA2', 'ChorusB1', 'VerseA1', 'ChorusB1']);
  expect(n.repeats).toBe(true);
});

test('devices are counted with examples and one place per section, most telling first', () => {
  const lc: Section = {
    name: 'Bridge', chords: [chord('Am'), chord('Am/G#'), chord('Am/G'), chord('Am/F#')],
    line_cliches: [{ notes: ['A', 'G#', 'G', 'F#'], direction: 'descending', start_position: 0, chord_symbols: ['Am', 'Am/G#', 'Am/G', 'Am/F#'], held_tones: ['C', 'E'] }],
  };
  const n = buildTeacherNotes([verse, chorus, verse, lc], key);
  expect(n.devices.map(d => d.id)).toEqual(['line_cliche', 'secondary_dominant', 'borrowed']);
  const sd = n.devices[1];
  expect(sd.count).toBe(2);
  expect(sd.examples).toEqual([{ text: 'A7 (V7/ii)' }]);
  expect(sd.places).toEqual([{ s: 0, c: 1, section: 'Verse', symbol: 'A7' }, { s: 2, c: 1, section: 'Verse', symbol: 'A7' }]);
  expect(n.devices[2].examples).toEqual([{ text: 'Fm (iv)' }]);
  expect(n.devices[0].learn).toBe('line_cliche');
});

test('a song with every chord in the key has no devices, and key moves are listed', () => {
  const d: Key = { root_name: 'D', root: 2, mode: 'major', scale_pitches: [] };
  const up: Section = { name: 'Last chorus', chords: [chord('D')], key: d, key_change: { from_key: key, to_key: d, relation: 'other' } };
  const n = buildTeacherNotes([{ name: 'Verse', chords: [chord('C'), chord('F')] }, up], key);
  expect(n.devices).toEqual([]);
  expect(n.repeats).toBe(false);
  expect(n.moves).toEqual([{ s: 1, section: 'Last chorus', to: d, relation: 'other', home: false }]);
});

// Live check of Something (13 Dec 2026): verses with one chord changed got letters D, E, G.
test('sections with mostly the same chords share a letter', () => {
  const v1: Section = { name: 'Verse', chords: ['C', 'Cmaj7', 'C7', 'F', 'D7', 'G', 'Am', 'D', 'G'].map(x => chord(x)) };
  const v2: Section = { name: 'Verse', chords: ['C', 'Cmaj7', 'C7', 'F', 'D7', 'G', 'Am', 'D7', 'G'].map(x => chord(x)) };
  const br: Section = { name: 'Bridge', chords: ['A', 'C#m', 'F#m', 'D', 'G', 'A'].map(x => chord(x)) };
  const n = buildTeacherNotes([v1, br, v2], key);
  expect(n.form.map(p => p.letter)).toEqual(['A', 'B', 'A']);
});

test('a deceptive cadence shows where it lands; a chord in a key area names that key', () => {
  const a: Key = { root_name: 'A', root: 9, mode: 'major', scale_pitches: [] };
  const sec: Section = {
    name: 'Bridge',
    chords: [
      chord('G/D', { deceptive_resolution: 'V-vi', is_diatonic: true }), chord('Am'),
      borrowed('G', 'bVII'),
    ],
  };
  sec.chords[2] = { ...sec.chords[2], local_key: a, local_numeral: 'bVII' };
  const n = buildTeacherNotes([sec], key);
  expect(n.devices.find(d => d.id === 'deceptive')!.examples).toEqual([{ text: 'G/D → Am' }]);
  expect(n.devices.find(d => d.id === 'borrowed')!.examples).toEqual([{ text: 'G (bVII)', key: a }]);
});

// אין לי ארץ אחרת has a Dorian feel: its major IV is the mode, not a borrowed chord.
test('the mode’s own chord is not listed as borrowed when the song has that feel', () => {
  const dm: Key = { root_name: 'D', root: 2, mode: 'natural_minor', scale_pitches: [] };
  const g = chord('G', { is_diatonic: false, roman_numeral: 'IV', interpretations: [
    { type: 'borrowed', detail: 'Borrowed from D Dorian', confidence: 0.8 },
  ] });
  const sec: Section = { name: 'Verse', chords: [chord('Dm'), g, chord('Dm')] };
  expect(buildTeacherNotes([sec], dm, 'dorian').devices).toEqual([]);
  expect(buildTeacherNotes([sec], dm, null).devices.map(d => d.id)).toEqual(['borrowed']);
});

test('A4 reads as Asus4; going back to the song key is a return home', () => {
  expect(displaySymbol('A4')).toBe('Asus4');
  expect(displaySymbol('A4/E')).toBe('Asus4/E');
  expect(displaySymbol('Am7')).toBe('Am7');
  const a: Key = { root_name: 'A', root: 9, mode: 'major', scale_pitches: [] };
  const solo: Section = { name: 'Solo', chords: [chord('C')], key, key_change: { from_key: a, to_key: key, relation: 'chromatic_mediant' } };
  expect(buildTeacherNotes([solo], key).moves[0].home).toBe(true);
});

// Live check of release 160: the bridge is in A major (its numerals are), so its
// chords must say so; a Middle 8 with a tag kept a letter of its own.
test('chords in a section that modulated name its key; a section with chords added keeps its letter', () => {
  const a: Key = { root_name: 'A', root: 9, mode: 'major', scale_pitches: [] };
  const bridge: Section = { name: 'Bridge', key: a, chords: [chord('A'), borrowed('G', 'bVII'), chord('A')] };
  const n = buildTeacherNotes([bridge], key);
  expect(n.devices[0].examples).toEqual([{ text: 'G (bVII)', key: a }]);
  const m1: Section = { name: 'Middle 8', chords: ['A', 'C#m', 'F#m', 'A', 'D', 'G', 'A'].map(x => chord(x)) };
  const m2: Section = { name: 'Middle 8', chords: ['A', 'A', 'C#m', 'F#m', 'A', 'D', 'G', 'A', 'C', 'G', 'F', 'Eb', 'D'].map(x => chord(x)) };
  const v: Section = { name: 'Verse', chords: ['C', 'Cmaj7', 'C7', 'F'].map(x => chord(x)) };
  expect(buildTeacherNotes([m1, v, m2], key).form.map(p => p.letter)).toEqual(['A', 'B', 'A']);
});

// Live check (13 Dec 2026), Something on Ultimate Guitar (version 2): a two-chord "Middle 8: A C" sketch
// near the top, then the full Middle 8; they got letters B and E.
test('a part named like an earlier one, whose chords hold the earlier ones, gets its letter', () => {
  const ch = (xs: string) => xs.split(' ').map(x => chord(x));
  const sketch: Section = { name: 'Middle 8', chords: ch('A C') };
  const verse: Section = { name: 'Verse 1', chords: ch('C Cmaj7 C7 F') };
  const full: Section = { name: 'Middle 8', chords: ch('A C#m/G# F#m7 A/E D G A A C#m/G# F#m7 A/E D G C') };
  const other: Section = { name: 'Outro', chords: ch('A C') };
  expect(buildTeacherNotes([sketch, verse, full], key).form.map(p => p.letter)).toEqual(['A', 'B', 'A']);
  // The name matters: an Outro on A C is not the Middle 8 just because its chords fit inside it.
  expect(buildTeacherNotes([full, verse, other], key).form.map(p => p.letter)).toEqual(['A', 'B', 'C']);
});
