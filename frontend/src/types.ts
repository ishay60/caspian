// Task 1.3.1: BeatPosition interface
export interface BeatPosition {
  beat: number;          // 1-based beat number
  subdivision: number;   // 0 = on beat, 1 = "and", 2 = "e", 3 = "a"
}

// Task 1.3.2: BarChord interface
export interface BarChord {
  symbol: string;
  beat_position: BeatPosition;
  duration_beats: number | null;
}

// Task 1.3.3: BarNote interface
export interface BarNote {
  pitch: string;                    // e.g., "A", "C#"
  octave: number;                   // default 4
  beat_position: BeatPosition;
  duration_beats: number;           // default 0.5
  technique?: string;               // optional
}

// Task 1.3.4: TabNote interface
export interface TabNote {
  string: number;                   // 1-6 (1 = high E)
  fret: number;                     // 0-24
  beat_position: BeatPosition;
  duration_beats: number;
  technique?: string;
}

// Task 1.3.5: BarContent interface
export interface BarContent {
  chords: BarChord[];
  notes: BarNote[];
  tab: TabNote[];
  label?: string;
}

// Task 1.3.6: Bar interface
export interface Bar {
  time_signature: [number, number];  // tuple as array
  content: BarContent;
  lyrics_fragment: string;
  is_expandable: boolean;
}

// Task 1.3.7: BarAnalysis interface
export interface BarAnalysis {
  bar_index: number;
  chord_analyses: ChordAnalysis[];  // references ChordAnalysis below
  harmonic_rhythm: string;           // "static" | "half-bar" | "per-beat" | "syncopated"
  has_riff: boolean;
  riff_analysis?: string;
}

export interface Interpretation {
  type: string;
  detail: string;
  confidence: number;
}

export interface ChordAnalysis {
  symbol: string;
  root_name: string;
  root: number;
  quality: string;
  bass_name: string;
  bass: number;
  pitches: number[];
  is_inverted: boolean;
  roman_numeral: string;
  is_diatonic: boolean;
  diatonic_in_scales: string[];
  interpretations: Interpretation[];
  bass_motion_from_previous: string | null;
  common_tones_with_previous: string[];
  common_tones_with_next: string[];
  deceptive_resolution: string | null;
  secondary_dominant: string | null;
  /** The chord's job in the key: tonic (rest), subdominant (moves away), dominant (pulls home). */
  harmonic_function?: 'tonic' | 'subdominant' | 'dominant' | null;
  /** Set when the section moves through keys and this chord is in another one (D7 in G). */
  local_key?: Key | null;
  /** The chord's numeral in local_key (D7 in G = V7). */
  local_numeral?: string | null;
  /** The chord belongs to local_key: coloured as diatonic there. */
  local_diatonic?: boolean;
  /** The mode this chord is a signature chord of (bVII in Mixolydian), if any. */
  mode_signature?: ModeName | null;
}

/** The modes Caspian reads from chords, besides plain major and minor. */
export type ModeName = 'mixolydian' | 'dorian' | 'lydian' | 'aeolian' | 'phrygian' | 'phrygian_dominant';

/** The mode a song or section sounds in, read from its chords. */
export interface ModeInfo {
  mode: ModeName;
  /** The mode's home chord: for Freygish, often the V of the sheet's minor key. */
  tonic: number;
  tonic_name: string;
  /** Numerals of the chords that show it, e.g. "bVII". */
  signature: string;
}

export interface BassNote {
  pitch: number;
  name: string;
  chord_symbol: string;
  position: number;
  motion_from_previous: string | null;
}

export interface ChromaticRun {
  notes: string[];
  direction: string;
  start_position: number;
  length: number;
}

export interface Pattern {
  type: string;
  detail: string;
  positions: number[];
}

export interface ChordLyricsLine {
  chords: [number, string][];  // [column_position, chord_symbol]
  lyrics: string;
  /** false: the source didn't say which word each chord is on ("chords | lyrics"). */
  aligned?: boolean;
}

/** One voice moving by half steps while the rest of the harmony holds (F–E–Eb–D over C). */
export interface LineCliche {
  notes: string[];
  direction: string;
  start_position: number;
  chord_symbols: string[];
  held_tones: string[];
}

export interface Cadence {
  type: 'authentic' | 'plagal' | 'minor_plagal' | 'half' | string;
  detail: string;
  /** Index of the arriving chord in the section's chords */
  position: number;
  /** e.g. "V7–I" */
  numerals: string;
}

export interface KeyChange {
  from_key: Key;
  to_key: Key;
  relation: 'dominant' | 'subdominant' | 'relative' | 'parallel' | 'chromatic_mediant' | 'other' | string;
  pivot_symbol?: string | null;
  pivot_from_numeral?: string | null;
  pivot_to_numeral?: string | null;
}

export interface Section {
  name: string;
  chords: ChordAnalysis[];
  bass_line?: BassNote[];
  chromatic_runs?: ChromaticRun[];
  patterns?: Pattern[];
  lines?: ChordLyricsLine[];
  bars?: BarAnalysis[];  // Task 1.3.8: optional for backward compatibility
  /** The key this section's numerals are in; differs from the song's after a modulation. */
  key?: Key | null;
  key_change?: KeyChange | null;
  line_cliches?: LineCliche[];
  cadences?: Cadence[];
  /** Runs of chords in other keys, when the section moves through keys. */
  key_areas?: KeyArea[];
  /** Keys a major third apart that the section cycles through (Coltrane changes). */
  key_cycle?: KeyCycle | null;
  /** Set when the section has a mode of its own, other than the song's. */
  mode?: ModeInfo | null;
}

export interface KeyArea {
  key: Key;
  start: number;
  end: number;
  arrival?: number | null;
  /** "ii–V–I", "V7–I", "none", or "ii–V" / "V7" for a turnaround at the end. */
  approach: string;
}

export interface KeyCycle {
  interval: 'major_third' | string;
  keys: string[];
  moves: ('up' | 'down' | string)[];
  start_root: number;
  detail: string;
}

export interface Key {
  root_name: string;
  root: number;
  mode: string;
  scale_pitches: number[];
}

export interface ChordLyricPair {
  chords: string;
  lyrics: string;
}

export interface TabEvent {
  bar: number;
  /** Where the notes fall in the bar, 0 to 1, from the tab's spacing. */
  position?: number;
  /** Notes struck together, low to high, with octave ("E3"). */
  notes: string[];
  /** "string:fret" for each note, string 1 = the top line. */
  frets: string[];
  /** The chord the stacked notes make, if they make one. */
  chord?: string | null;
  /** The top note, spelled in the key, and its degree there ("3", "b7"). */
  melody?: string | null;
  degree?: string | null;
  techniques?: string[];
  /** The chord under the top note, that chord's key, and what the note is to each. */
  over_chord?: string | null;
  local_key?: string | null;
  key_degree?: string | null;
  in_key?: boolean | null;
  chord_role?: string | null;
}

/** The tab's top notes against each bar's chord and local key. */
export interface MelodyFit {
  notes: number;
  in_key: number;
  chord_tones: number;
  /** "C over Bb7 (bar 4, 9)" */
  outside: string[];
}

/** One tab staff read as notes (prototype). */
export interface TabStaff {
  tuning: string[];
  bars: number;
  repeat: number;
  events: TabEvent[];
  chords: string[];
  /** The staff as written, top line first. */
  lines?: string[];
  melody_fit?: MelodyFit | null;
  /** For a fetched sheet: the index of the section the staff sits in. */
  section?: number | null;
  /** How many of the section's lines come before the staff (none: after them all). */
  line?: number | null;
}

export interface AnalysisResult {
  title: string;
  artist: string;
  key: Key | null;
  sections?: Section[];
  segmentation_suggested?: boolean;
  pairs?: ChordLyricPair[];
  tabs?: TabStaff[];
  /** A fetched sheet as paste-box text (chords over lyrics), for correcting it. */
  sheet_text?: string;
  /** No chord symbols in the paste: the chords come from the tab's stacked notes. */
  chords_from_tab?: boolean;
  /** A tab page with no chords and no stated key: the key is a guess from its notes. */
  key_estimated?: boolean;
  /** Set by the app, not the server: the search found no tab and this sheet has none either. */
  no_tab_found?: boolean;
  /** The capo fret a fetched sheet is written for; the song sounds this much higher. */
  capo?: number;
  /** 'mixolydian' or 'dorian' when a major/minor-key song sounds in that mode. */
  modal_color?: 'mixolydian' | 'dorian' | null;
  /** The mode the song sounds in, if not plain major/minor. */
  mode?: ModeInfo | null;
}

export interface LlmSectionNarrative {
  name: string;
  narrative: string;
}

export interface LlmAnalysisResult {
  sections: LlmSectionNarrative[];
  overall_summary: string;
}

export interface SearchResult {
  title: string;
  artist: string;
  source: 'ultimate_guitar' | 'tab4u';
  url: string;
  rating: number;
  rating_count: number;
  /** The site's version number (UG "ver 7"), 0 if none. */
  version?: number;
  /** The song's other versions on the same site, best first. */
  versions?: SearchResult[];
  /** 'lyrics': the page has the words only (Tab4u "ללא אקורדים"), nothing to analyze. */
  kind?: 'chords' | 'tab' | 'lyrics' | 'gp';
  /** For a tab: the part of the song it covers ("solo", "intro"); "" for the whole song. */
  part?: string;
  /** The song's tablature pages on the same site, best first. */
  tabs?: SearchResult[];
  /** The song's Guitar Pro files on the same site (UG "Pro"), best first: linked, not opened by Caspian. */
  gp_files?: SearchResult[];
  /** How well it names the query: 2 the title, 1 every word, 0 a loose match. */
  match?: number;
}

export interface PreviewSection {
  name: string;
  chord_count: number;
  first_chords: string[];
}

export interface FormatPreview {
  key?: string;
  title?: string;
  artist?: string;
  sections: PreviewSection[];
}

export interface DetectFormatResponse {
  format: string;
  confidence: 'high' | 'medium' | 'low';
  preview?: FormatPreview;
  error?: string;
}

export interface ChordSubstitution {
  symbol: string;
  sub_type: string;
  reasoning: string;
  confidence: number;
  voice_leading_distance: number;
  common_tone_count: number;
}
