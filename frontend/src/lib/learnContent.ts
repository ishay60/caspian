import type { HarmonicFunction } from './chordColor';
import type { Language } from './i18n';
import { parseChordRoot } from './transpose';

/** One idea the analysis uses, explained with a short example you can hear. */
export interface LearnTopic {
  id: string;
  /** The colour this idea gives a chord on the sheet, if it has one. */
  fn?: HarmonicFunction;
  title: Record<Language, string>;
  text: Record<Language, string>;
  /** What the example shows, e.g. "C major: I – vi – IV – V". */
  exampleLabel: Record<Language, string>;
  example: string[];
  source: { label: string; url: string };
}

/** Intervals above the root for the chord qualities the examples use. */
const QUALITY: Record<string, number[]> = {
  '': [0, 4, 7],
  m: [0, 3, 7],
  '7': [0, 4, 7, 10],
  maj7: [0, 4, 7, 11],
  m7: [0, 3, 7, 10],
  mmaj7: [0, 3, 7, 11],
  m6: [0, 3, 7, 9],
  dim: [0, 3, 6],
  dim7: [0, 3, 6, 9],
};

/** Pitch classes and bass of a chord symbol such as "Am7/G" (for playing an example). */
export function chordSound(symbol: string): { pitches: number[]; bass: number } {
  const [main, slash] = symbol.split('/');
  const [, root, quality] = parseChordRoot(main);
  const steps = QUALITY[quality] ?? QUALITY[''];
  const pitches = steps.map(s => (root + s) % 12);
  const bass = slash ? parseChordRoot(slash)[1] : root;
  return { pitches, bass };
}

/**
 * The page's topics, in the order a player meets them on a sheet: the colours
 * first, then the ideas the section notes name. Every claim links its source.
 */
export const LEARN_TOPICS: LearnTopic[] = [
  {
    id: 'diatonic', fn: 'diatonic',
    title: { en: 'Diatonic', he: 'דיאטוני' },
    text: {
      en: 'A chord built only from the seven notes of the key. In C major those are C D E F G A B, so C, Dm, Em, F, G, Am and Bdim are all diatonic. Most of any pop or folk song is diatonic. In a minor key, the major V (E or E7 in A minor) also counts: it uses the raised 7th of harmonic minor.',
      he: 'אקורד שבנוי רק משבעת הצלילים של הסולם. בדו מז׳ור הצלילים הם C D E F G A B, ולכן C, Dm, Em, F, G, Am ו-Bdim כולם דיאטוניים. רוב השירים בפופ ובזמר בנויים בעיקר מאקורדים דיאטוניים. בסולם מינורי גם ה-V המז׳ורי (E או E7 בלה מינור) נחשב: הוא משתמש בצליל השביעי המוגבה של המינור ההרמוני.',
    },
    exampleLabel: { en: 'C major: I – vi – IV – V', he: 'דו מז׳ור: I – vi – IV – V' },
    example: ['C', 'Am', 'F', 'G'],
    source: { label: 'Wikipedia: Diatonic and chromatic', url: 'https://en.wikipedia.org/wiki/Diatonic_and_chromatic' },
  },
  {
    id: 'secondary_dominant', fn: 'secondary_dominant',
    title: { en: 'Secondary dominant', he: 'דומיננטה משנית' },
    text: {
      en: 'The V (or V7) of a chord other than home. A7 is the V of Dm, so in C major it is written V/ii: it borrows a C# from D minor and leans hard toward Dm. It makes the next chord feel like a small home for a moment.',
      he: 'ה-V (או V7) של אקורד שאינו הבית. A7 הוא ה-V של Dm, ולכן בדו מז׳ור כותבים אותו V/ii: הוא לוקח את הצליל C# מרה מינור ונמשך חזק אל Dm. לרגע האקורד הבא נשמע כמו בית קטן.',
    },
    exampleLabel: { en: 'C major: I – V7/ii – ii – V7 – I', he: 'דו מז׳ור: I – V7/ii – ii – V7 – I' },
    example: ['C', 'A7', 'Dm', 'G7', 'C'],
    source: { label: 'Wikipedia: Secondary chord', url: 'https://en.wikipedia.org/wiki/Secondary_chord' },
  },
  {
    id: 'borrowed', fn: 'borrowed',
    title: { en: 'Borrowed (modal mixture)', he: 'שאול (ערבוב מודוסים)' },
    text: {
      en: 'A chord taken from the parallel key: same home note, other mode. In C major, Fm comes from C minor. The F – Fm – C ending is a classic: the A of F drops to Ab, then to G.',
      he: 'אקורד שנלקח מהסולם המקביל: אותו צליל בית, מודוס אחר. בדו מז׳ור, Fm מגיע מדו מינור. הסיום F – Fm – C הוא קלאסי: הצליל A של F יורד ל-Ab ואז ל-G.',
    },
    exampleLabel: { en: 'C major: I – IV – iv – I', he: 'דו מז׳ור: I – IV – iv – I' },
    example: ['C', 'F', 'Fm', 'C'],
    source: { label: 'Open Music Theory: Modal mixture', url: 'https://viva.pressbooks.pub/openmusictheory/chapter/modal-mixture/' },
  },
  {
    id: 'diminished', fn: 'diminished',
    title: { en: 'Diminished passing chord', he: 'אקורד מעבר מוקטן' },
    text: {
      en: 'A diminished chord between two chords a step apart, so the bass climbs by half steps. C#dim7 between C and Dm acts as the vii°7 of Dm: it pulls into it like a dominant without its root.',
      he: 'אקורד מוקטן בין שני אקורדים שמרוחקים צעד זה מזה, כך שהבס עולה בחצאי טונים. C#dim7 בין C ל-Dm פועל כ-vii°7 של Dm: הוא נמשך אליו כמו דומיננטה בלי הצליל היסודי שלה.',
    },
    exampleLabel: { en: 'C major: I – #i°7 – ii – V7', he: 'דו מז׳ור: I – #i°7 – ii – V7' },
    example: ['C', 'C#dim7', 'Dm', 'G7'],
    source: { label: 'Wikipedia: Passing chord', url: 'https://en.wikipedia.org/wiki/Passing_chord' },
  },
  {
    id: 'deceptive', fn: 'deceptive',
    title: { en: 'Deceptive cadence', he: 'קדנצה מטעה' },
    text: {
      en: 'A phrase ends on V, the ear expects home (I), and the music goes to vi instead. Caspian marks it only where a phrase or loop ends on it: G → Am inside a repeating C G Am F loop is just the loop going round, not a cadence.',
      he: 'משפט מגיע ל-V, האוזן מצפה לבית (I), והמוזיקה הולכת במקום זה ל-vi. כספיאן מסמן את זה רק במקום שבו משפט או לופ נגמרים: G → Am בתוך לופ חוזר C G Am F הוא פשוט הלופ שמסתובב, לא קדנצה.',
    },
    exampleLabel: { en: 'C major: I – IV – V7 – vi', he: 'דו מז׳ור: I – IV – V7 – vi' },
    example: ['C', 'F', 'G7', 'Am'],
    source: { label: 'Wikipedia: Cadence', url: 'https://en.wikipedia.org/wiki/Cadence' },
  },
  {
    id: 'other', fn: 'other',
    title: { en: 'Non-diatonic (chromatic colour)', he: 'לא דיאטוני (צבע כרומטי)' },
    text: {
      en: 'A chord outside the key that none of the reasons above explains. It is shown in grey: a colour chord, chosen for its sound. The chord panel still says which notes are outside the key.',
      he: 'אקורד מחוץ לסולם שאף אחת מהסיבות שלמעלה לא מסבירה. הוא מוצג באפור: אקורד צבע, שנבחר בגלל הצליל שלו. חלון האקורד עדיין מראה אילו צלילים נמצאים מחוץ לסולם.',
    },
    exampleLabel: { en: 'C major: I – bIII – IV – I', he: 'דו מז׳ור: I – bIII – IV – I' },
    example: ['C', 'Eb', 'F', 'C'],
    source: { label: 'Wikipedia: Diatonic and chromatic', url: 'https://en.wikipedia.org/wiki/Diatonic_and_chromatic' },
  },
  {
    id: 'tritone_sub',
    title: { en: 'Tritone substitution', he: 'תחליף טריטון' },
    text: {
      en: 'A dominant replaced by the dominant a tritone away: Db7 instead of G7 before C. Both chords share the same two guide tones (B/Cb and F), so the pull home stays, and the bass slides down by half steps: D – Db – C.',
      he: 'דומיננטה שמוחלפת בדומיננטה שנמצאת במרחק טריטון: Db7 במקום G7 לפני C. לשני האקורדים יש אותם שני צלילים מובילים (B/Cb ו-F), ולכן המשיכה הביתה נשארת, והבס גולש למטה בחצאי טונים: D – Db – C.',
    },
    exampleLabel: { en: 'C major: ii7 – subV7 – Imaj7', he: 'דו מז׳ור: ii7 – subV7 – Imaj7' },
    example: ['Dm7', 'Db7', 'Cmaj7'],
    source: { label: 'Wikipedia: Tritone substitution', url: 'https://en.wikipedia.org/wiki/Tritone_substitution' },
  },
  {
    id: 'line_cliche',
    title: { en: 'Line cliché', he: 'קו קלישאה (line cliché)' },
    text: {
      en: 'One chord held while a single voice moves down by half steps inside it: A – G# – G – F# over A minor. The harmony barely changes, but the moving line gives it motion. Caspian names it when it finds that line.',
      he: 'אקורד אחד נשאר, וקול אחד בתוכו יורד בחצאי טונים: A – G# – G – F# מעל לה מינור. ההרמוניה כמעט לא משתנה, אבל הקו הנע נותן תנועה. כספיאן מציין את זה כשהוא מוצא קו כזה.',
    },
    exampleLabel: { en: 'A minor: Am – Am(maj7) – Am7 – Am6', he: 'לה מינור: Am – Am(maj7) – Am7 – Am6' },
    example: ['Am', 'Ammaj7', 'Am7', 'Am6'],
    source: { label: 'The Jazz Piano Site: Line clichés', url: 'https://www.thejazzpianosite.com/jazz-piano-lessons/jazz-chord-progressions/line-cliches/' },
  },
  {
    id: 'key_area',
    title: { en: 'Key areas and key changes', he: 'אזורי סולם ושינויי סולם' },
    text: {
      en: 'Sometimes a passage treats another chord as home for a while (tonicization), usually by reaching it through its own ii – V. When a whole passage moves to a new key, that is a key change (modulation). Caspian then writes the numerals of that passage in its new key and lists the keys above the section.',
      he: 'לפעמים קטע מתייחס לאקורד אחר כאל בית לזמן מה (טוניקליזציה), בדרך כלל כשמגיעים אליו דרך ii – V משלו. כשקטע שלם עובר לסולם חדש, זה שינוי סולם (מודולציה). כספיאן כותב אז את הספרות של הקטע בסולם החדש ומציג את הסולמות מעל החלק.',
    },
    exampleLabel: { en: 'C major, then F reached by its ii – V', he: 'דו מז׳ור, ואז F דרך ה-ii – V שלו' },
    example: ['C', 'Am', 'Gm7', 'C7', 'F'],
    source: { label: 'Wikipedia: Tonicization', url: 'https://en.wikipedia.org/wiki/Tonicization' },
  },
  {
    id: 'modes',
    title: { en: 'Modes', he: 'מודוסים' },
    text: {
      en: 'Major and minor are two of seven modes. Mixolydian is major with a lowered 7th, so in G it has F, not F#: G – F – C – G is pure Mixolydian rock. Dorian is minor with a raised 6th. When a borrowed chord comes from one of these modes, the chord panel names it: F in a G major song comes from G Mixolydian.',
      he: 'מז׳ור ומינור הם שניים משבעה מודוסים. מיקסולידי הוא מז׳ור עם שביעית מונמכת, ולכן בסול יש בו F ולא F#: G – F – C – G הוא רוק מיקסולידי טהור. דורי הוא מינור עם שישית מוגבהת. כשאקורד שאול מגיע מאחד המודוסים האלה, חלון האקורד מציין אותו: F בשיר בסול מז׳ור מגיע מסול מיקסולידי.',
    },
    exampleLabel: { en: 'G Mixolydian: I – bVII – IV – I', he: 'סול מיקסולידי: I – bVII – IV – I' },
    example: ['G', 'F', 'C', 'G'],
    source: { label: 'Twentieth- and Twenty-First-Century Music (Univ. of Iowa): Mode', url: 'https://pressbooks.uiowa.edu/twentieth-and-twenty-first-century-music/chapter/mode/' },
  },
];

/** The topic that explains a colour, for links from the colour key and the chord panel. */
export function learnAnchor(fn: HarmonicFunction): string {
  return `#learn-${fn}`;
}
