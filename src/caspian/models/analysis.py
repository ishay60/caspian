"""Analysis result dataclasses."""

from __future__ import annotations

from dataclasses import dataclass, field

from caspian.models.chord import Chord
from caspian.models.input import ChordLyricsLine
from caspian.models.key import Key


@dataclass
class ModeReading:
    """The mode a passage sounds in, read from its chords (analysis/modes.py)."""
    mode: str                       # "mixolydian", "dorian", "lydian", "aeolian", "phrygian", "phrygian_dominant"
    tonic: int                      # pitch class of the mode's home chord
    tonic_name: str
    signature: str                  # the numerals that show the mode, e.g. "bVII"
    positions: list[int] = field(default_factory=list)   # indices of the chords that show it


@dataclass(frozen=True)
class AnalysisInterpretation:
    """A single interpretation of a chord's function."""
    type: str           # "chromatic_approach", "rootless_dom7b9", "borrowed", etc.
    detail: str         # Human-readable explanation
    confidence: float   # 0.0 to 1.0


@dataclass
class ChordAnalysis:
    """Complete analysis of a single chord in context."""
    chord: Chord
    roman_numeral: str = ""
    is_diatonic: bool = False
    diatonic_in_scales: list[str] = field(default_factory=list)
    interpretations: list[AnalysisInterpretation] = field(default_factory=list)
    bass_motion_from_previous: str | None = None
    common_tones_with_previous: list[int] = field(default_factory=list)
    common_tones_with_next: list[int] = field(default_factory=list)
    deceptive_resolution: str | None = None
    secondary_dominant: str | None = None
    # "tonic", "subdominant" or "dominant": the chord's job in the key (None if unclear)
    harmonic_function: str | None = None
    # Set when the section moves through keys and this chord sits in one that
    # is not the section's: the key, and the chord's numeral in it (D7 in G = V7).
    local_key: Key | None = None
    local_numeral: str | None = None
    local_diatonic: bool = False   # the chord belongs to local_key
    # The mode this chord is a signature chord of (bVII in Mixolydian), if any.
    mode_signature: str | None = None


@dataclass
class BassNote:
    """A single note in the bass line."""
    pitch: int
    name: str
    chord_symbol: str
    position: int
    motion_from_previous: str | None = None


@dataclass
class ChromaticRun:
    """A sequence of chromatic bass motion."""
    notes: list[BassNote]
    direction: str = ""  # "ascending" or "descending"
    start_position: int = 0
    length: int = 0


@dataclass
class Pattern:
    """A detected harmonic pattern."""
    type: str       # "repeated_progression", "pedal_point", etc.
    detail: str
    positions: list[int] = field(default_factory=list)


@dataclass
class LineCliche:
    """One voice moving by half steps while the rest of the harmony holds.

    F → Am → Cm/Eb → D7: the F falls F–E–Eb–D while C stays in every chord.
    """
    notes: list[int]            # the moving line, as pitch classes
    direction: str              # "ascending" or "descending"
    start_position: int         # index of the first chord in the section
    chord_symbols: list[str]
    held_tones: list[int]       # pitch classes held in every chord of the run


@dataclass
class Cadence:
    """A resolution into the tonic, or a section that stops on the dominant."""
    type: str        # "authentic", "plagal", "minor_plagal", "half"
    detail: str      # e.g. "C7 → F: V7–I"
    position: int    # index of the chord that resolves (the arrival)
    numerals: str = ""  # e.g. "V7–I", without the chord symbols


@dataclass
class KeyChange:
    """How a section that is in a new key got there from the previous section."""
    from_key: Key
    to_key: Key
    relation: str              # "dominant", "subdominant", "relative", "parallel", "chromatic_mediant", "other"
    pivot_symbol: str | None = None     # a chord at the seam that belongs to both keys
    pivot_from_numeral: str | None = None
    pivot_to_numeral: str | None = None


@dataclass
class KeyArea:
    """A run of chords in one key, inside a section that moves through keys."""
    key: Key
    start: int                 # index of the first chord (the ii or V that leads in)
    end: int                   # index of the last chord, inclusive
    arrival: int | None        # index of the tonic chord, None for a turnaround at the end
    approach: str              # "ii–V–I", "V7–I", "none", or "ii–V"/"V7" for an ending turnaround


@dataclass
class KeyCycle:
    """Keys an equal interval apart that the section moves between (Coltrane changes)."""
    interval: str              # "major_third"
    keys: list[str]            # key names, in the order the music first reaches them
    moves: list[str]           # "down" / "up" by a major third, one per key change
    start_root: int
    detail: str


@dataclass
class BarAnalysis:
    """Analysis of a single bar.

    Contains harmonic analysis and rhythmic information for one bar.
    Links to the individual chord analyses within the bar.

    Attributes:
        bar_index: 0-based index of this bar in the section
        chord_analyses: List of chord analyses for chords in this bar
        harmonic_rhythm: Description of chord change frequency
            - "static": One chord for entire bar
            - "half-bar": Chord changes at half-bar (beat 3 in 4/4)
            - "per-beat": Chord changes on each beat
            - "syncopated": Chord changes on off-beats or irregular timing
        has_riff: Whether this bar contains a riff or melodic fill
        riff_analysis: Optional description of the riff if present
    """
    bar_index: int
    chord_analyses: list[ChordAnalysis] = field(default_factory=list)
    harmonic_rhythm: str = "static"  # "static", "half-bar", "per-beat", "syncopated"
    has_riff: bool = False
    riff_analysis: str | None = None


@dataclass
class SectionAnalysis:
    """Analysis of a song section.

    Contains both legacy chord-based analysis and new bar-based analysis.

    Attributes:
        name: Section name (e.g., "verse", "chorus")
        chords: Legacy flat list of chord analyses (for backward compatibility)
        bass_line: Bass line analysis
        chromatic_runs: Detected chromatic motion
        patterns: Detected harmonic patterns
        lines: Legacy chord-lyrics line analysis (for backward compatibility)
        bars: New bar-based analysis list
    """
    name: str
    chords: list[ChordAnalysis] = field(default_factory=list)
    bass_line: list[BassNote] = field(default_factory=list)
    chromatic_runs: list[ChromaticRun] = field(default_factory=list)
    patterns: list[Pattern] = field(default_factory=list)
    lines: list[ChordLyricsLine] = field(default_factory=list)
    bars: list[BarAnalysis] = field(default_factory=list)
    key: Key | None = None                  # the key this section was analysed in
    key_change: KeyChange | None = None     # set when the section is in a different key from the one before
    line_cliches: list[LineCliche] = field(default_factory=list)
    cadences: list[Cadence] = field(default_factory=list)
    key_areas: list[KeyArea] = field(default_factory=list)
    key_cycle: KeyCycle | None = None
    mode: ModeReading | None = None      # the mode the section sounds in, if not plain major/minor


@dataclass
class SongAnalysis:
    """Complete analysis of a song."""
    title: str
    artist: str
    key: Key
    sections: list[SectionAnalysis] = field(default_factory=list)
    # "mixolydian" or "dorian" when the song in a major/minor key sounds in that mode.
    modal_color: str | None = None
    # The mode the song sounds in (any of modes.MODES), with its home and signature chords.
    mode: ModeReading | None = None
