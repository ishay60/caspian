// Hebrew for the explanation sentences the analysis server writes in English
// (interpretation details, substitution reasons, bass motion). The server
// builds them from a fixed set of templates, so each template is matched here
// and rebuilt in Hebrew with the same chord names and numerals. Anything not
// matched is shown as the server wrote it.
//
// Terms follow the app's Hebrew labels in i18n.ts: מקביל is the relative key,
// "אותה טוניקה" the parallel one; interval names are the usual Hebrew ones
// (https://www.hamichlol.org.il/טרצה_גדולה, https://www.hamichlol.org.il/מרווח_זך).

import type { Language } from './i18n';

const MODES: Record<string, string> = {
  'natural minor': 'מינור טבעי',
  'harmonic minor': 'מינור הרמוני',
  'melodic minor': 'מינור מלודי',
  'dorian': 'דוריאני',
  'phrygian dominant': 'פריגי דומיננטי',
  'phrygian': 'פריגי',
  'major': 'מז׳ור',
  'minor': 'מינור',
  'mixolydian': 'מיקסולידי',
};

const INTERVALS: Record<string, string> = {
  'unison': 'פרימה',
  'minor 2nd': 'סקונדה קטנה',
  'major 2nd': 'סקונדה גדולה',
  'minor 3rd': 'טרצה קטנה',
  'major 3rd': 'טרצה גדולה',
  'perfect 4th': 'קוורטה זכה',
  'tritone': 'טריטון',
  'perfect 5th': 'קווינטה זכה',
  'minor 6th': 'סקסטה קטנה',
  'major 6th': 'סקסטה גדולה',
  'minor 7th': 'ספטימה קטנה',
  'major 7th': 'ספטימה גדולה',
  'a minor third': 'טרצה קטנה',
  'a major third': 'טרצה גדולה',
};

const FUNCTIONS: Record<string, string> = {
  tonic: 'טוניקה',
  subdominant: 'סובדומיננטה',
  dominant: 'דומיננטה',
};

const mode = (m: string) => MODES[m.toLowerCase()] ?? m;
const interval = (i: string) => INTERVALS[i] ?? i;
const dir = (d: string) => (d === 'ascending' ? 'עולה' : 'יורד');

type Rule = [RegExp, (...m: string[]) => string];

const RULES: Rule[] = [
  // Interpretations (src/caspian/analysis)
  [/^Borrowed from (\S+) (.+)$/, (_, k, m) => `שאול מ-${k} ${mode(m)}`],
  [/^The key's dominant, with the raised 7th of harmonic minor$/,
    () => 'הדומיננטה של הסולם, עם הצליל השביעי המוגבה של המינור ההרמוני'],
  [/^Tritone substitute for (\S+): it slides down a half step to (\S+) instead of \S+ falling a fifth to \S+$/,
    (_, v, t) => `תחליף טריטון ל-${v}: יורד חצי טון אל ${t}, במקום ש-${v} ירד בקווינטה אל ${t}`],
  [/^Backdoor dominant: bVII7 of (\S+), resolving up a whole step instead of (\S+) falling a fifth$/,
    (_, t, v) => `דומיננטת דלת אחורית: bVII7 של ${t}, עולה טון שלם במקום ש-${v} ירד בקווינטה`],
  [/^(\S+): with (\S+) it makes a ii–V into (\S+)$/,
    (_, two, dom, target) => `${two}: יחד עם ${dom} הוא יוצר ii–V אל ${target}`],
  [/^(\S+) in (\S+) (major|minor)(?: \((.+)\))?$/,
    (_, num, k, m, role) => `${num} ב-${k} ${mode(m)}${role ? ` (${role})` : ''}`],
  [/^(\S+) → (\S+) is part of the repeating loop (.+), not a deceptive cadence$/,
    (_, a, b, loop) => `${a} → ${b} הוא חלק מהלופ החוזר ${loop}, ולא קדנצה מטעה`],
  [/^Chromatic mediant of the tonic (\S+): roots (.+) apart, sharing only (\S+)$/,
    (_, t, gap, n) => `מדיאנטה כרומטית של הטוניקה ${t}: השורשים במרחק ${interval(gap)}, והצליל המשותף היחיד הוא ${n}`],
  [/^Chromatic mediant of (\S+): roots (.+) apart, sharing only (\S+)$/,
    (_, c, gap, n) => `מדיאנטה כרומטית של ${c}: השורשים במרחק ${interval(gap)}, והצליל המשותף היחיד הוא ${n}`],
  [/^Chromatic (ascending|descending) from (\S+) \(bass (\S+)\)$/,
    (_, d, c, b) => `מהלך כרומטי ${dir(d)} מ-${c} (בס ${b})`],
  [/^Chromatic (ascending|descending) to (\S+) \(bass (\S+)\)$/,
    (_, d, c, b) => `מהלך כרומטי ${dir(d)} אל ${c} (בס ${b})`],
  [/^Common-tone dim with (\S+) \(shares (.+)\)$/,
    (_, c, s) => `מוקטן עם צליל משותף ל-${c} (משותפים: ${s})`],
  [/^Common tones with (\S+) \(shares (.+)\)$/,
    (_, c, s) => `צלילים משותפים עם ${c} (${s})`],
  [/^Rootless (\S+) → resolves to (\S+) \(V7♭9 of degree (\S+)\)$/,
    (_, r, c, d) => `${r} בלי שורש, נפתר אל ${c} (V7♭9 של דרגה ${d})`],
  [/^Rootless (\S+) → resolves to (\S+)$/, (_, r, c) => `${r} בלי שורש, נפתר אל ${c}`],
  [/^Rootless (\S+) \(V7♭9 of degree (\S+)\)$/, (_, r, d) => `${r} בלי שורש (V7♭9 של דרגה ${d})`],
  [/^Rootless (\S+)$/, (_, r) => `${r} בלי שורש`],
  [/^V\+ — dominant with raised 5th → resolves to (\S+) \((\S+) → (\S+), chromatic leading tone to tonic 3rd\)$/,
    (_, c, a, b) => `V+, דומיננטה עם קווינטה מוגבהת, נפתרת אל ${c} (${a} → ${b}, צליל מוביל כרומטי לטרצה של הטוניקה)`],
  [/^V\+ — dominant with raised 5th → resolves to (\S+)$/,
    (_, c) => `V+, דומיננטה עם קווינטה מוגבהת, נפתרת אל ${c}`],
  [/^V\+ — dominant with raised 5th$/, () => 'V+, דומיננטה עם קווינטה מוגבהת'],
  [/^V\+\/(\S+) — augmented secondary dominant resolving to (\S+)$/,
    (_, t, c) => `V+/${t}, דומיננטה משנית מוגדלת שנפתרת אל ${c}`],
  [/^III\+ from (\S+) harmonic minor \(raised 7th degree creates augmented triad\)$/,
    (_, k) => `III+ מ-${k} מינור הרמוני (הדרגה השביעית המוגבהת יוצרת משולש מוגדל)`],
  [/^Raised 5th \((\S+)\) resolves (up|down) by half step to (\S+) in (\S+)$/,
    (_, n, d, t, c) => `הקווינטה המוגבהת (${n}) נפתרת חצי טון ${d === 'up' ? 'למעלה' : 'למטה'} אל ${t} ב-${c}`],
  [/^Raised 5th \((\S+)\) approached chromatically from (\S+) in (\S+)$/,
    (_, n, f, c) => `לקווינטה המוגבהת (${n}) מגיעים בצעד כרומטי מ-${f} ב-${c}`],
  [/^Keys a major third apart: (.+)\. Each is reached by its own V7 or ii–V, so the music changes key instead of staying in one\.$/,
    (_, keys) => `סולמות במרחק טרצה גדולה: ${keys}. לכל אחד מגיעים ב-V7 או ii–V משלו, כך שהמוזיקה עוברת סולם ולא נשארת באחד`],
  [/^Repeated: (.+)$/, (_, p) => `חוזר: ${p}`],
  [/^Pedal on (\S+) \(positions (\S+)\)$/, (_, n, p) => `צליל עוגב על ${n} (מיקומים ${p})`],

  // Substitution reasons (src/caspian/substitution/engine.py)
  [/^Tritone substitution: (\S+) replaces (\S+) \(roots are a tritone apart, share the same tritone interval between 3rd and 7th\)$/,
    (_, s, o) => `תחליף טריטון: ${s} מחליף את ${o} (השורשים במרחק טריטון, ושניהם חולקים את אותו טריטון בין הטרצה לספטימה)`],
  [/^Relative major: (\S+) is the relative major of (\S+) \(shares 2 of 3 tones\)$/,
    (_, s, o) => `מז׳ור מקביל: ${s} הוא המז׳ור המקביל של ${o} (2 מתוך 3 צלילים משותפים)`],
  [/^Relative minor: (\S+) is the relative minor of (\S+) \(shares 2 of 3 tones\)$/,
    (_, s, o) => `מינור מקביל: ${s} הוא המינור המקביל של ${o} (2 מתוך 3 צלילים משותפים)`],
  [/^Parallel (major|minor): (\S+) shares the same root as (\S+) but with (?:major|minor) quality$/,
    (_, m, s, o) => `אותה טוניקה ב${m === 'major' ? 'מז׳ור' : 'מינור'}: ל-${s} אותו שורש כמו ${o}, אבל הוא ${m === 'major' ? 'מז׳ורי' : 'מינורי'}`],
  [/^Diatonic (\S+) exchange: (\S+) \((\S+)\) can substitute for (\S+) \(both have \S+ function\)$/,
    (_, f, sl, s, ol) => `החלפה דיאטונית בתוך פונקציית ה${FUNCTIONS[f] ?? f}: ${sl} (${s}) יכול להחליף את ${ol} (לשניהם תפקיד של ${FUNCTIONS[f] ?? f})`],
  [/^Modal interchange: (\S+) \((\S+)\) borrowed from parallel (.+)$/,
    (_, s, l, m) => `שאילה ממודוס מקביל: ${s} (${l}) שאול מ${mode(m)} על אותה טוניקה`],
  [/^Secondary dominant: (\S+) is (\S+) \(dominant of (\S+)\)$/,
    (_, d, n, t) => `דומיננטה משנית: ${d} הוא ${n} (הדומיננטה של ${t})`],
];

export function localizeDetail(text: string, lang: Language): string {
  if (lang !== 'he' || !text) return text;
  for (const [re, build] of RULES) {
    const m = text.match(re);
    if (m) return build(...m);
  }
  return text;
}

const SUB_TYPES_HE: Record<string, string> = {
  tritone: 'תחליף טריטון',
  relative: 'מקביל',
  parallel: 'אותה טוניקה',
  diatonic: 'החלפה דיאטונית',
  modal_interchange: 'שאילה ממודוס מקביל',
  dominant_chain: 'דומיננטה משנית',
};

export function subTypeLabel(subType: string, lang: Language): string {
  if (lang === 'he' && SUB_TYPES_HE[subType]) return SUB_TYPES_HE[subType];
  const text = subType.replace(/_/g, ' ');
  return text.charAt(0).toUpperCase() + text.slice(1);
}

const BASS_HE: Record<string, string> = {
  static: 'הבס נשאר במקום',
  chromatic_asc: 'כרומטית למעלה',
  chromatic_desc: 'כרומטית למטה',
  step_asc: 'צעד למעלה',
  step_desc: 'צעד למטה',
  leap_asc: 'קפיצה למעלה',
  leap_desc: 'קפיצה למטה',
};

export function bassMotionLabel(motion: string, lang: Language): string {
  if (lang === 'he' && BASS_HE[motion]) return BASS_HE[motion];
  return motion.replace(/_/g, ' ');
}
