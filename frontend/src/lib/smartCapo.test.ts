import { expect, test } from 'vitest';
import { rankCapos, shapeCost, shapeFor, suggestCapo } from './smartCapo';

test('open shapes cost nothing, F/B/Bm a partial barre, the rest a barre', () => {
  expect(['C', 'G', 'Am', 'E7', 'Dm7', 'Fmaj7', 'Asus4', 'G/B'].map(shapeCost)).toEqual([0, 0, 0, 0, 0, 0, 0, 0]);
  expect(['F', 'Bm', 'B'].map(shapeCost)).toEqual([1, 1, 1]);
  expect(['Bb', 'Eb', 'Gm', 'C#m', 'Ab7'].map(shapeCost)).toEqual([2, 2, 2, 2, 2]);
  expect(shapeCost('Bdim')).toBeNull(); // the same at every fret
});

test('shapes move down by the capo fret, slash bass too', () => {
  expect(shapeFor('Bb', 3)).toBe('G');
  expect(shapeFor('Gm7', 3)).toBe('Em7');
  expect(shapeFor('F/A', 3)).toBe('D/F#');
});

test('a song in Bb gets capo 3 with G shapes', () => {
  const song = ['Bb', 'Eb', 'F', 'Gm', 'Bb', 'Eb', 'F', 'Bb'];
  const s = suggestCapo(song, 0);
  expect(s?.best.fret).toBe(3);
  expect(s?.best.barres).toEqual([]);
  expect(s?.now.barres.sort()).toEqual(['Bb', 'Eb', 'F', 'Gm']);
});

test('a song already in open shapes gets no suggestion', () => {
  expect(suggestCapo(['G', 'C', 'D', 'Em'], 0)).toBeNull();
  expect(rankCapos(['G', 'C', 'D', 'Em'])[0].fret).toBe(0);
});

test('Ab major (Ab Db Eb Fm): capo 1 gives G C D Em', () => {
  expect(suggestCapo(['Ab', 'Db', 'Eb', 'Fm'], 0)?.best.fret).toBe(1);
});

test('with a capo on already, the suggestion is relative to the sounding chords', () => {
  // A sheet written as G shapes with capo 3 sounds Bb: already the best.
  expect(suggestCapo(['Bb', 'Eb', 'F', 'Gm'], 3)).toBeNull();
});
