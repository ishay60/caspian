import { expect, test } from 'vitest';
import { buildTeacherNotes } from './teacherNotes';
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
  expect(sd.examples).toEqual(['A7 (V7/ii)']);
  expect(sd.places).toEqual([{ s: 0, c: 1, section: 'Verse', symbol: 'A7' }, { s: 2, c: 1, section: 'Verse', symbol: 'A7' }]);
  expect(n.devices[2].examples).toEqual(['Fm (iv)']);
  expect(n.devices[0].learn).toBe('line_cliche');
});

test('a song with every chord in the key has no devices, and key moves are listed', () => {
  const d: Key = { root_name: 'D', root: 2, mode: 'major', scale_pitches: [] };
  const up: Section = { name: 'Last chorus', chords: [chord('D')], key: d, key_change: { from_key: key, to_key: d, relation: 'other' } };
  const n = buildTeacherNotes([{ name: 'Verse', chords: [chord('C'), chord('F')] }, up], key);
  expect(n.devices).toEqual([]);
  expect(n.repeats).toBe(false);
  expect(n.moves).toEqual([{ s: 1, section: 'Last chorus', to: d, relation: 'other' }]);
});
