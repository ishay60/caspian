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
  /** Shown under another topic (the modes under "Modes"), not in the page's top list. */
  parent?: string;
  /** The notes of the scale, e.g. "D E F G A B C" (for the modes). */
  scale?: string;
  /** Songs that use it, each with where that is said. */
  songs?: { name: string; note?: Record<Language, string>; url: string }[];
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
      en: 'Major and minor are two of seven modes. All seven use the notes of one major scale, each starting from a different note, so each has its own mix of high and low steps and its own sound. Three are "major" (Ionian, Lydian, Mixolydian: a major chord on the home note), four are "minor" (Dorian, Phrygian, Aeolian, Locrian). A song sounds in a mode when the chord only that mode has keeps coming back and resolves home: F in a G song (Mixolydian), D in an A minor song (Dorian). Caspian names the mode next to the key when it hears that, marks those chords with a small dot, and names a section\'s own mode when it differs from the song\'s. The key and numerals stay major or minor, so the sheet still reads the usual way.',
      he: 'מז׳ור ומינור הם שניים משבעה מודוסים. כל השבעה משתמשים בצלילים של סולם מז׳ור אחד, וכל אחד מתחיל מצליל אחר, ולכן לכל אחד יש סדר אחר של טונים וחצאי טונים וצליל משלו. שלושה הם "מז׳וריים" (יוני, לידי, מיקסולידי: אקורד מז׳ור על צליל הבית) וארבעה "מינוריים" (דורי, פריגי, אאולי, לוקרי). שיר נשמע במודוס כשהאקורד שרק למודוס הזה יש חוזר שוב ושוב ונפתר הביתה: F בשיר בסול (מיקסולידי), D בשיר בלה מינור (דורי). כספיאן כותב את המודוס ליד הסולם כשהוא שומע את זה, מסמן את האקורדים האלה בנקודה קטנה, ומציין מודוס של חלק כשהוא שונה מזה של השיר. הסולם והספרות נשארים מז׳ור או מינור, כך שהדף נקרא כרגיל.',
    },
    exampleLabel: { en: 'G Mixolydian: I – bVII – IV – I', he: 'סול מיקסולידי: I – bVII – IV – I' },
    example: ['G', 'F', 'C', 'G'],
    source: { label: 'Open Music Theory: Diatonic modes', url: 'https://viva.pressbooks.pub/openmusictheory/chapter/diatonic-modes/' },
  },
  {
    id: 'mode-ionian', parent: 'modes', scale: 'C D E F G A B',
    title: { en: 'Ionian (major)', he: 'יוני (מז׳ור)' },
    text: {
      en: 'The major scale itself. Its home chord is major, IV and V are major, and the 7th note is a half step under home, so V pulls hard back to I. Most pop, folk and Israeli songs are here, and Caspian says nothing extra about them.',
      he: 'סולם המז׳ור עצמו. אקורד הבית מז׳ורי, IV ו-V מז׳וריים, והצליל השביעי נמצא חצי טון מתחת לבית, ולכן V נמשך חזק בחזרה ל-I. רוב שירי הפופ, הזמר והשירים הישראליים נמצאים כאן, וכספיאן לא מוסיף עליהם דבר.',
    },
    exampleLabel: { en: 'C Ionian: I – IV – V – I', he: 'דו יוני: I – IV – V – I' },
    example: ['C', 'F', 'G', 'C'],
    source: { label: 'Open Music Theory: Diatonic modes', url: 'https://viva.pressbooks.pub/openmusictheory/chapter/diatonic-modes/' },
  },
  {
    id: 'mode-dorian', parent: 'modes', scale: 'A B C D E F# G',
    title: { en: 'Dorian', he: 'דורי' },
    text: {
      en: 'Minor with a raised 6th. In A Dorian the 6th is F#, so the IV chord is D major instead of Dm. Its signature is the "Dorian shuttle": i – IV – i – IV. Caspian hears Dorian in a minor song when the major IV keeps going back to i.',
      he: 'מינור עם שישית מוגבהת. בלה דורי השישית היא F#, ולכן אקורד ה-IV הוא D מז׳ור ולא Dm. הסימן שלו הוא "המעבורת הדורית": i – IV – i – IV. כספיאן שומע דורי בשיר מינורי כשה-IV המז׳ורי חוזר שוב ושוב ל-i.',
    },
    exampleLabel: { en: 'A Dorian: i – IV – i – IV', he: 'לה דורי: i – IV – i – IV' },
    example: ['Am7', 'D', 'Am7', 'D'],
    source: { label: 'Open Music Theory: Modal schemas', url: 'https://viva.pressbooks.pub/openmusictheory/chapter/modal-schemas/' },
    songs: [
      { name: 'Oye Como Va (Tito Puente, Santana)', url: 'https://en.wikipedia.org/wiki/Dorian_mode' },
      { name: 'Scarborough Fair', url: 'https://en.wikipedia.org/wiki/Dorian_mode' },
      { name: 'Get Lucky (Daft Punk)', note: { en: 'a Dorian shuttle, though more ambiguous', he: 'מעבורת דורית, אם כי פחות חד־משמעית' }, url: 'https://viva.pressbooks.pub/openmusictheory/chapter/modal-schemas/' },
    ],
  },
  {
    id: 'mode-phrygian', parent: 'modes', scale: 'E F G A B C D',
    title: { en: 'Phrygian', he: 'פריגי' },
    text: {
      en: 'Minor with a lowered 2nd: the note just above home is only a half step up. That gives the bII chord (F in E Phrygian), a major chord that sinks straight back onto the minor tonic. Rocking between i and bII is the Phrygian sound of much metal and of flamenco.',
      he: 'מינור עם שנייה מונמכת: הצליל שמעל הבית רחוק ממנו רק חצי טון. משם בא אקורד ה-bII (F במי פריגי), אקורד מז׳ור ששוקע ישר בחזרה לאקורד הבית המינורי. נדנוד בין i ל-bII הוא הצליל הפריגי של הרבה מטאל ופלמנקו.',
    },
    exampleLabel: { en: 'E Phrygian: i – bII – i – bII', he: 'מי פריגי: i – bII – i – bII' },
    example: ['Em', 'F', 'Em', 'F'],
    source: { label: 'Dummies: Phrygian mode on the guitar', url: 'https://www.dummies.com/art-center/music/guitar/how-to-play-the-guitar-in-phrygian-mode/' },
    songs: [
      { name: 'Remember Tomorrow (Iron Maiden)', note: { en: 'Em – F', he: 'Em – F' }, url: 'https://www.dummies.com/art-center/music/guitar/how-to-play-the-guitar-in-phrygian-mode/' },
      { name: 'Symphony of Destruction (Megadeth)', note: { en: 'F5 – E5', he: 'F5 – E5' }, url: 'https://www.dummies.com/art-center/music/guitar/how-to-play-the-guitar-in-phrygian-mode/' },
    ],
  },
  {
    id: 'mode-phrygian_dominant', parent: 'modes', scale: 'E F G# A B C D',
    title: { en: 'Phrygian dominant (Freygish, Hijaz)', he: 'פריגי דומיננטי (פריגיש, חיג׳אז)' },
    text: {
      en: 'Phrygian with a major 3rd, so home is a major chord with the half step above it: E F G# A B C D. It is the "Jewish scale" of Hebrew prayer and klezmer (Ahava Rabbah, Freygish) and maqam Hijaz in Arabic music. Its chords are I, bII, iv and vii (E, F, Am, Dm in E). A chord sheet usually writes it as the minor key a fifth below (E F Dm looks like A minor), so Caspian names the mode\'s own home chord: the E, not the Am.',
      he: 'פריגי עם טרצה גדולה, כך שהבית הוא אקורד מז׳ור עם חצי טון מעליו: E F G# A B C D. זה "הסולם היהודי" של התפילה והכליזמר (אהבה רבה, פריגיש) ומקאם חיג׳אז במוזיקה הערבית. האקורדים שלו הם I, bII, iv ו-vii (E, F, Am, Dm במי). דף אקורדים כותב אותו בדרך כלל כמינור שנמצא קווינטה מתחתיו (E F Dm נראה כמו לה מינור), ולכן כספיאן מציין את אקורד הבית של המודוס עצמו: E, לא Am.',
    },
    exampleLabel: { en: 'G Phrygian dominant (Hava Nagila): I – iv – I – vii – I', he: 'סול פריגי דומיננטי (הבה נגילה): I – iv – I – vii – I' },
    example: ['G', 'Cm', 'G', 'Fm', 'G'],
    source: { label: 'Wikipedia: Phrygian dominant scale', url: 'https://en.wikipedia.org/wiki/Phrygian_dominant_scale' },
    songs: [
      { name: 'Hava Nagila (הבה נגילה)', note: { en: 'verse in G Phrygian dominant', he: 'הבית בסול פריגי דומיננטי' }, url: 'https://www.hooktheory.com/theorytab/view/abraham-zevi-idelsohn/hava-nagila' },
      { name: 'Misirlou', url: 'https://en.wikipedia.org/wiki/Phrygian_dominant_scale' },
      { name: 'הסולם הספרדי / פריגי דומיננטי (גיטר פריק)', note: { en: 'Hebrew lesson: E – F, chords I bII iv vii', he: 'שיעור בעברית: E – F, אקורדים I bII iv vii' }, url: 'https://guitarfreak.co.il/%D7%A1%D7%95%D7%9C%D7%9E%D7%95%D7%AA-%D7%A1%D7%95%D7%9C%D7%9D-%D7%A4%D7%A8%D7%99%D7%92%D7%99-%D7%93%D7%95%D7%9E%D7%99%D7%A0%D7%A0%D7%98-%D7%A1%D7%95%D7%9C%D7%9D-%D7%A1%D7%A4%D7%A8%D7%93%D7%99/' },
    ],
  },
  {
    id: 'mode-lydian', parent: 'modes', scale: 'C D E F# G A B',
    title: { en: 'Lydian', he: 'לידי' },
    text: {
      en: 'Major with a raised 4th (F# in C). That turns the II chord major: D in C. Its signatures are the "Lydian shuttle" I – II – I – II and the Lydian cadence II – IV – I. A D7 that goes on to G is not Lydian: that is the V of V.',
      he: 'מז׳ור עם רביעית מוגבהת (F# בדו). זה הופך את אקורד ה-II למז׳ורי: D בדו. הסימנים שלו הם "המעבורת הלידית" I – II – I – II והקדנצה הלידית II – IV – I. D7 שממשיך ל-G הוא לא לידי: זו הדומיננטה של הדומיננטה.',
    },
    exampleLabel: { en: 'C Lydian: I – II – IV – I', he: 'דו לידי: I – II – IV – I' },
    example: ['C', 'D', 'F', 'C'],
    source: { label: 'Open Music Theory: Modal schemas', url: 'https://viva.pressbooks.pub/openmusictheory/chapter/modal-schemas/' },
    songs: [
      { name: 'Sara (Fleetwood Mac)', note: { en: 'Lydian shuttle', he: 'מעבורת לידית' }, url: 'https://viva.pressbooks.pub/openmusictheory/chapter/modal-schemas/' },
      { name: 'Forget You (Cee Lo Green)', note: { en: 'Lydian cadence', he: 'קדנצה לידית' }, url: 'https://viva.pressbooks.pub/openmusictheory/chapter/modal-schemas/' },
      { name: 'Blue Jay Way (The Beatles)', url: 'https://en.wikipedia.org/wiki/Lydian_mode' },
    ],
  },
  {
    id: 'mode-mixolydian', parent: 'modes', scale: 'G A B C D E F',
    title: { en: 'Mixolydian', he: 'מיקסולידי' },
    text: {
      en: 'Major with a lowered 7th: F instead of F# in G. Home has no leading note, so instead of V – I, rock leans on bVII: I – bVII (the "subtonic shuttle") and bVII – IV – I (the "double plagal"). When a song in a major key keeps using the major chord a whole step below home, Caspian says Mixolydian.',
      he: 'מז׳ור עם שביעית מונמכת: F במקום F# בסול. אין צליל מוביל אל הבית, ולכן במקום V – I הרוק נשען על bVII: I – bVII ("מעבורת התת־טוניקה") ו-bVII – IV – I ("הפלגאלית הכפולה"). כששיר במז׳ור חוזר שוב ושוב לאקורד המז׳ורי שטון שלם מתחת לבית, כספיאן אומר מיקסולידי.',
    },
    exampleLabel: { en: 'G Mixolydian: I – bVII – IV – I', he: 'סול מיקסולידי: I – bVII – IV – I' },
    example: ['G', 'F', 'C', 'G'],
    source: { label: 'Open Music Theory: Modal schemas', url: 'https://viva.pressbooks.pub/openmusictheory/chapter/modal-schemas/' },
    songs: [
      { name: 'Sweet Home Alabama (Lynyrd Skynyrd)', url: 'https://en.wikipedia.org/wiki/Mixolydian_mode' },
      { name: 'Norwegian Wood (The Beatles)', url: 'https://en.wikipedia.org/wiki/Mixolydian_mode' },
      { name: 'Tired of Waiting for You (The Kinks)', note: { en: 'subtonic shuttle', he: 'מעבורת תת־טוניקה' }, url: 'https://viva.pressbooks.pub/openmusictheory/chapter/modal-schemas/' },
    ],
  },
  {
    id: 'mode-aeolian', parent: 'modes', scale: 'A B C D E F G',
    title: { en: 'Aeolian (natural minor)', he: 'אאולי (מינור טבעי)' },
    text: {
      en: 'Minor with no raised notes: no G# in A minor, so no major V. Instead the music moves through bVI and bVII: the "Aeolian shuttle" i – bVII – bVI – bVII and the "Aeolian cadence" bVI – bVII – i. Caspian says Aeolian when a minor song uses bVI and bVII and never the major V or the Dorian IV.',
      he: 'מינור בלי צלילים מוגבהים: אין G# בלה מינור, ולכן אין V מז׳ורי. במקום זה המוזיקה עוברת דרך bVI ו-bVII: "המעבורת האאולית" i – bVII – bVI – bVII ו"הקדנצה האאולית" bVI – bVII – i. כספיאן אומר אאולי כששיר מינורי משתמש ב-bVI וב-bVII ואף פעם לא ב-V המז׳ורי או ב-IV הדורי.',
    },
    exampleLabel: { en: 'A Aeolian: i – bVII – bVI – bVII – i', he: 'לה אאולי: i – bVII – bVI – bVII – i' },
    example: ['Am', 'G', 'F', 'G', 'Am'],
    source: { label: 'Open Music Theory: Modal schemas', url: 'https://viva.pressbooks.pub/openmusictheory/chapter/modal-schemas/' },
    songs: [
      { name: 'Somebody That I Used to Know (Gotye)', note: { en: 'Aeolian shuttle in the chorus', he: 'מעבורת אאולית בפזמון' }, url: 'https://viva.pressbooks.pub/openmusictheory/chapter/modal-schemas/' },
      { name: 'All Along the Watchtower (Bob Dylan)', url: 'https://en.wikipedia.org/wiki/Aeolian_mode' },
      { name: 'Losing My Religion (R.E.M.)', url: 'https://en.wikipedia.org/wiki/Aeolian_mode' },
    ],
  },
  {
    id: 'mode-locrian', parent: 'modes', scale: 'B C D E F G A',
    title: { en: 'Locrian', he: 'לוקרי' },
    text: {
      en: 'The seventh mode: both the 2nd and the 5th are lowered, so the home chord is diminished (B D F). It is the only mode whose tonic chord is diminished, and it is almost never used in folk or pop. Caspian does not look for it.',
      he: 'המודוס השביעי: גם השנייה וגם החמישית מונמכות, ולכן אקורד הבית מוקטן (B D F). זה המודוס היחיד שאקורד הבית שלו מוקטן, והוא כמעט לא מופיע בזמר ובפופ. כספיאן לא מחפש אותו.',
    },
    exampleLabel: { en: 'B Locrian: i° – bII – i°', he: 'סי לוקרי: i° – bII – i°' },
    example: ['Bdim', 'C', 'Bdim'],
    source: { label: 'Wikipedia: Locrian mode', url: 'https://en.wikipedia.org/wiki/Locrian_mode' },
  },
];

/** The topic that explains a colour, for links from the colour key and the chord panel. */
export function learnAnchor(fn: HarmonicFunction): string {
  return `#learn-${fn}`;
}
