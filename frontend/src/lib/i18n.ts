/** Lightweight i18n system for Caspian. */

export type Language = 'en' | 'he';

export interface LanguageDef {
  id: Language;
  label: string;
  /** Native name shown in picker */
  native: string;
  dir: 'ltr' | 'rtl';
}

export const languages: LanguageDef[] = [
  { id: 'en', label: 'English', native: 'English', dir: 'ltr' },
  { id: 'he', label: 'Hebrew', native: 'עברית', dir: 'rtl' },
];

const en = {
  // App header
  appName: 'Caspian',
  appSubtitle: 'Harmonic Analysis',
  tuner: 'Tuner',
  loadingTuner: 'Loading tuner...',

  // Color legend
  diatonic: 'Diatonic',
  secDom: 'Sec. Dom',
  borrowed: 'Borrowed',
  dim: 'Dim',
  deceptive: 'Deceptive',

  // Input modes
  pasteText: 'Paste',
  lyricsFirst: 'Lyrics first',
  searchOnline: 'Search online',
  pasteChordSheet: 'Paste Chord Sheet',
  lyricsFirstMode: 'Lyrics-First Mode',
  lyricsFirstDesc: 'Enter lyrics, then click to add chords above each word',
  searchOnlineSheets: 'Search Online Chord Sheets',

  // Settings bar
  view: 'View',
  theme: 'Theme',
  language: 'Lang',
  viewAll: 'All',
  viewStaff: 'Staff',
  viewPiano: 'Piano',
  viewGuitar: 'Guitar',
  toolboxOpen: 'Open toolbox',
  toolboxClose: 'Close toolbox',
  toolboxOn: 'on',
  toolboxOff: 'off',
  notationTypes: 'Notation types',
  toolboxHint: 'Toggle each type on or off. Hidden types stay out of the way until you need them.',

  // Analysis view
  untitled: 'Untitled',
  key: 'Key',
  generating: 'Generating...',
  generateNarrative: 'Write a narrative',
  fretboard: 'Fretboard',
  fretboardExplorer: 'Fretboard explorer',
  showScaleOnly: 'Show scale only',

  // Mode labels
  natural_minor: 'Natural Minor',
  harmonic_minor: 'Harmonic Minor',
  melodic_minor: 'Melodic Minor',
  dorian: 'Dorian',
  phrygian: 'Phrygian',
  phrygian_dominant: 'Phrygian Dominant',
  major: 'Major',
  mixolydian: 'Mixolydian',

  // Section view
  edited: 'edited',
  play: 'Play',
  practice: 'Practice',
  analysisDetails: 'Analysis details',
  nonDiatonicEvents: 'Non-diatonic events',
  deceptiveResolutions: 'Deceptive resolutions',
  chromaticMotion: 'Chromatic motion',
  pair: 'pair',
  run: 'run',
  apply: 'Apply',
  analyzing: 'Analyzing...',
  cancel: 'Cancel',

  // Chord detail panel
  nonDiatonic: 'Non-diatonic',
  inBass: 'in bass',
  piano: 'Piano',
  guitar: 'Guitar',
  bassMotion: 'Bass motion',
  commonTonesPrev: 'Common tones with prev',
  commonTonesNext: 'Common tones with next',
  interpretations: 'Interpretations',

  // Interpretation types
  chromatic_approach_from: 'Chromatic approach',
  chromatic_approach_to: 'Chromatic approach',
  rootless_dom7b9: 'Rootless dom7♭9',
  common_tone_dim: 'Common-tone dim',
  borrowedChord: 'Borrowed chord',
  secondary_dominant: 'Secondary dominant',

  // Bass line
  bassLine: 'Bass line',

  // Transpose bar
  reset: 'Reset',
  capo: 'Capo',
  noCap: 'No capo',
  capoFret: 'Capo: fret',

  // Song library & search
  savedSongs: 'Saved songs',
  saveCurrent: 'Save this song',
  noSavedSongs: 'No saved songs yet.',
  analyzeSave: 'Analyze a song and save it here.',
  searchPlaceholder: 'Search chords, keys, songs...',
  filterSecDom: 'Sec. Dom',
  filterBorrowed: 'Borrowed',
  filterDeceptive: 'Deceptive',
  filterDim: 'Dim',
  noResults: 'No songs match your search.',
  library: 'Library',
  // Revamp (2026-12)
  tagline: 'Paste a chord sheet. See what every chord is doing.',
  heroLead: 'Caspian finds the key, writes the roman numerals, and marks borrowed chords, secondary dominants, diminished passing chords and deceptive cadences on the song itself.',
  trySample: 'Try it with',
  sampleTitle: 'יום שישי חזר',
  settings: 'Settings',
  themeDay: 'Day',
  themeNight: 'Night',
  show: 'Show',
  editInput: 'Edit input',
  newSong: 'New song',
  inspectorEmpty: 'Select any chord to see what it is doing and what could replace it.',
  close: 'Close',
  substitutions: 'Substitutions',
  showAllN: 'Show all',
  showFewer: 'Show fewer',
  noSubstitutions: 'No substitutions for this chord.',
  findingSubstitutions: 'Finding substitutions…',
  secondaryDominantFull: 'Secondary dominant',
  diminishedFull: 'Diminished',
  sheetView: 'Chord sheet',
  playView: 'Play',
  analysisViewLabel: 'Analysis',
  scanSheet: 'Scan a photo',
  analyze: 'Analyze',
  addSection: 'Add section',
  aiNarrative: 'Write a narrative',
  aiNeedsKey: 'Add an Anthropic or OpenAI key in Settings to write a narrative.',
  apiKeys: 'Narrative keys',
  apiKeysHelp: 'Stored only in this browser and sent with each narrative request. The server does not keep it.',
  clear: 'Clear',
  chords: 'chords',
  sections: 'sections',
  transposeDown: 'Down a half step',
  transposeUp: 'Up a half step',
  harmonyMap: 'Harmony of the whole song, section by section',
  inputLabel: 'Chord sheet',
  inputHelp: 'Any common format works: chords over lyrics, “chords | lyrics”, ChordPro, or bar lines.',
  editChords: 'Edit chords',
  mainNav: 'Main',
  diatonicDef: 'Built only from notes of the key.',
  secDomDef: 'The V of some chord other than the tonic, leaning toward it.',
  borrowedDef: 'Taken from a parallel mode, like a major-key chord inside a minor song.',
  dimDef: 'A diminished chord, usually a chromatic passing chord or a stand-in for a dominant.',
  deceptiveDef: 'A dominant that resolves somewhere other than home.',
  skipToContent: 'Skip to content',
  signIn: 'Sign in',
  sectionCol: 'Section',
  barsCol: 'Bars',
  chordsCol: 'Chords',
  harmonyCol: 'Colour chords',
  songSections: 'Sections',
  spineLabel: 'Song map',
  applyingSubstitution: 'Applying…',
  chordFunction: 'Function',
  otherNonDiatonic: 'Non-diatonic',
  selectChordHint: 'Tap a chord to inspect it.',
};

export type TranslationKeys = keyof typeof en;
export type Translations = Record<TranslationKeys, string>;

const he: Translations = {
  // App header
  appName: 'כספיאן',
  appSubtitle: 'ניתוח הרמוני',
  tuner: 'מכוון',
  loadingTuner: 'טוען מכוון...',

  // Color legend
  diatonic: 'דיאטוני',
  secDom: 'דומ. משנית',
  borrowed: 'שאול',
  dim: 'דימ',
  deceptive: 'מטעה',

  // Input modes
  pasteText: 'הדבק טקסט',
  lyricsFirst: 'מילים תחילה',
  searchOnline: 'חפש באינטרנט',
  pasteChordSheet: 'הדבק תרשים אקורדים',
  lyricsFirstMode: 'מצב מילים תחילה',
  lyricsFirstDesc: 'הזן מילים, ואז לחץ להוספת אקורדים מעל כל מילה',
  searchOnlineSheets: 'חפש תרשימי אקורדים באינטרנט',

  // Settings bar
  view: 'תצוגה',
  theme: 'ערכה',
  language: 'שפה',
  viewAll: 'הכל',
  viewStaff: 'תווים',
  viewPiano: 'פסנתר',
  viewGuitar: 'גיטרה',
  toolboxOpen: 'פתח סרגל כלים',
  toolboxClose: 'סגור סרגל כלים',
  toolboxOn: 'פועל',
  toolboxOff: 'כבוי',
  notationTypes: 'סוגי תיווי',
  toolboxHint: 'הפעל או כבה כל סוג. סוגים כבויים נשארים מחוץ לדרך עד שתצטרך אותם.',

  // Analysis view
  untitled: 'ללא שם',
  key: 'סולם',
  generating: 'מייצר...',
  generateNarrative: 'צור סיפור הרמוני',
  fretboard: 'לוח גריפים',
  fretboardExplorer: 'סייר לוח גריפים',
  showScaleOnly: 'הצג סולם בלבד',

  // Mode labels
  natural_minor: 'מינור טבעי',
  harmonic_minor: 'מינור הרמוני',
  melodic_minor: 'מינור מלודי',
  dorian: 'דוריאן',
  phrygian: 'פריגי',
  phrygian_dominant: 'פריגי דומיננטי',
  major: 'מז\'ור',
  mixolydian: 'מיקסולידי',

  // Section view
  edited: 'נערך',
  play: 'נגן',
  practice: 'תרגול',
  analysisDetails: 'פרטי ניתוח',
  nonDiatonicEvents: 'אירועים לא-דיאטוניים',
  deceptiveResolutions: 'פתרונות מטעים',
  chromaticMotion: 'תנועה כרומטית',
  pair: 'זוג',
  run: 'רצף',
  apply: 'החל',
  analyzing: 'מנתח...',
  cancel: 'בטל',

  // Chord detail panel
  nonDiatonic: 'לא-דיאטוני',
  inBass: 'בבס',
  piano: 'פסנתר',
  guitar: 'גיטרה',
  bassMotion: 'תנועת בס',
  commonTonesPrev: 'צלילים משותפים עם הקודם',
  commonTonesNext: 'צלילים משותפים עם הבא',
  interpretations: 'פרשנויות',

  // Interpretation types
  chromatic_approach_from: 'גישה כרומטית',
  chromatic_approach_to: 'גישה כרומטית',
  rootless_dom7b9: 'דומ7♭9 ללא יסוד',
  common_tone_dim: 'דימ צליל משותף',
  borrowedChord: 'אקורד שאול',
  secondary_dominant: 'דומיננטה משנית',

  // Bass line
  bassLine: 'קו בס',

  // Transpose bar
  reset: 'איפוס',
  capo: 'קאפו',
  noCap: 'ללא קאפו',
  capoFret: 'קאפו: סוגר',

  // Song library & search
  savedSongs: 'שירים שמורים',
  saveCurrent: 'שמור נוכחי',
  noSavedSongs: 'אין שירים שמורים.',
  analyzeSave: 'נתח שיר ושמור אותו כאן.',
  searchPlaceholder: 'חפש אקורדים, סולמות, שירים...',
  filterSecDom: 'דומ. משנית',
  filterBorrowed: 'שאול',
  filterDeceptive: 'מטעה',
  filterDim: 'דימ',
  noResults: 'לא נמצאו שירים תואמים.',
  library: 'ספרייה',
  // Revamp (2026-12)
  tagline: 'הדביקו תרשים אקורדים. ראו מה כל אקורד עושה.',
  heroLead: 'כספיאן מזהה את הסולם, כותב ספרות רומיות, ומסמן על השיר עצמו אקורדים שאולים, דומיננטות משניות, אקורדים מוקטנים וקדנצות מטעות.',
  trySample: 'נסו עם',
  sampleTitle: 'יום שישי חזר',
  settings: 'הגדרות',
  themeDay: 'יום',
  themeNight: 'לילה',
  show: 'הצג',
  editInput: 'עריכת הקלט',
  newSong: 'שיר חדש',
  inspectorEmpty: 'בחרו אקורד כדי לראות מה הוא עושה ומה יכול להחליף אותו.',
  close: 'סגירה',
  substitutions: 'תחליפים',
  showAllN: 'הצג הכל',
  showFewer: 'הצג פחות',
  noSubstitutions: 'אין תחליפים לאקורד הזה.',
  findingSubstitutions: 'מחפש תחליפים…',
  secondaryDominantFull: 'דומיננטה משנית',
  diminishedFull: 'מוקטן',
  sheetView: 'תרשים אקורדים',
  playView: 'נגינה',
  analysisViewLabel: 'ניתוח',
  scanSheet: 'סריקת תמונה',
  analyze: 'נתח',
  addSection: 'הוספת קטע',
  aiNarrative: 'כתיבת ניתוח מילולי',
  aiNeedsKey: 'הוסיפו מפתח Anthropic או OpenAI בהגדרות כדי לכתוב ניתוח מילולי.',
  apiKeys: 'מפתחות לניתוח מילולי',
  apiKeysHelp: 'נשמר רק בדפדפן הזה ונשלח עם כל בקשה. השרת לא שומר אותו.',
  clear: 'ניקוי',
  chords: 'אקורדים',
  sections: 'קטעים',
  transposeDown: 'חצי טון למטה',
  transposeUp: 'חצי טון למעלה',
  harmonyMap: 'ההרמוניה של כל השיר, קטע אחר קטע',
  inputLabel: 'תרשים אקורדים',
  inputHelp: 'כל פורמט נפוץ עובד: אקורדים מעל מילים, ״אקורדים | מילים״, ChordPro או תיבות.',
  editChords: 'עריכת אקורדים',
  mainNav: 'ראשי',
  diatonicDef: 'בנוי רק מצלילי הסולם.',
  secDomDef: 'הדומיננטה של אקורד אחר שאינו הטוניקה, ונמשכת אליו.',
  borrowedDef: 'נלקח ממודוס מקביל, למשל אקורד ממז׳ור בתוך שיר במינור.',
  dimDef: 'אקורד מוקטן, בדרך כלל אקורד מעבר כרומטי או תחליף לדומיננטה.',
  deceptiveDef: 'דומיננטה שנפתרת למקום אחר ולא הביתה.',
  skipToContent: 'דילוג לתוכן',
  signIn: 'התחברות',
  sectionCol: 'קטע',
  barsCol: 'תיבות',
  chordsCol: 'אקורדים',
  harmonyCol: 'אקורדים צבעוניים',
  songSections: 'קטעים',
  spineLabel: 'מפת השיר',
  applyingSubstitution: 'מחליף…',
  chordFunction: 'תפקיד',
  otherNonDiatonic: 'לא דיאטוני',
  selectChordHint: 'הקישו על אקורד כדי לבחון אותו.',
};

const translationMap: Record<Language, Translations> = { en, he };

export function getTranslations(lang: Language): Translations {
  return translationMap[lang] ?? translationMap.en;
}
