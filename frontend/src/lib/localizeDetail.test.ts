import { describe, expect, it } from 'vitest';
import { bassMotionLabel, localizeDetail, subTypeLabel } from './localizeDetail';

// Strings as the analysis server writes them (src/caspian/analysis, substitution/engine.py).
const CASES: [string, string][] = [
  ['Borrowed from E Natural Minor', 'שאול מ-E מינור טבעי'],
  ['Borrowed from A Dorian', 'שאול מ-A דוריאני'],
  ['ii7/IV: with Eb7 it makes a ii–V into IV', 'ii7/IV: יחד עם Eb7 הוא יוצר ii–V אל IV'],
  ['V7 in C major (V7–I)', 'V7 ב-C מז׳ור (V7–I)'],
  ['i7 in Bb minor (ii–V–I)', 'i7 ב-Bb מינור (ii–V–I)'],
  ['Chromatic mediant of A7: roots a minor third apart, sharing only E',
    'מדיאנטה כרומטית של A7: השורשים במרחק טרצה קטנה, והצליל המשותף היחיד הוא E'],
  ['Chromatic descending from D/F# (bass F#→F)', 'מהלך כרומטי יורד מ-D/F# (בס F#→F)'],
  ['Tritone substitute for C7: it slides down a half step to F instead of C7 falling a fifth to F',
    'תחליף טריטון ל-C7: יורד חצי טון אל F, במקום ש-C7 ירד בקווינטה אל F'],
  ['Backdoor dominant: bVII7 of Ab, resolving up a whole step instead of Eb7 falling a fifth',
    'דומיננטת דלת אחורית: bVII7 של Ab, עולה טון שלם במקום ש-Eb7 ירד בקווינטה'],
  ['Modal interchange: Db (VII) borrowed from parallel natural minor',
    'שאילה ממודוס מקביל: Db (VII) שאול ממינור טבעי על אותה טוניקה'],
  ['Relative minor: Am is the relative minor of C (shares 2 of 3 tones)',
    'מינור מקביל: Am הוא המינור המקביל של C (2 מתוך 3 צלילים משותפים)'],
  ['Rootless G7♭9 (V7♭9 of degree 3)', 'G7♭9 בלי שורש (V7♭9 של דרגה 3)'],
];

describe('localizeDetail', () => {
  it.each(CASES)('%s', (en, he) => {
    expect(localizeDetail(en, 'he')).toBe(he);
    expect(localizeDetail(en, 'en')).toBe(en);
  });

  it('leaves numerals and unknown text as written', () => {
    expect(localizeDetail('V7/V', 'he')).toBe('V7/V');
    expect(localizeDetail('Something new', 'he')).toBe('Something new');
  });

  it('labels substitution types and bass motion', () => {
    expect(subTypeLabel('modal_interchange', 'he')).toBe('שאילה ממודוס מקביל');
    expect(subTypeLabel('modal_interchange', 'en')).toBe('Modal interchange');
    expect(bassMotionLabel('leap_desc', 'he')).toBe('קפיצה למטה');
    expect(bassMotionLabel('leap_desc', 'en')).toBe('leap desc');
  });
});
