"""Harmonic function (tonic / subdominant / dominant) and cadences.

Functional harmony groups chords by the job they do in a key: tonic chords are
at rest (I, and vi and iii, which prolong it), subdominant or predominant
chords (ii, IV) move away from it, and dominant chords (V, vii°) pull back to
it (https://musictheory.pugetsound.edu/mt21c/HarmonicFunction.html).

Dominant pull comes from the leading tone, the note a half step below the
tonic. A chord borrowed onto the 5th or 7th degree without it (the minor v,
the bVII) has no such pull and is counted as subdominant colour, which is how
12tone hears the Fm in the chorus of "Life On Mars?".

Cadences here are resolutions into the tonic triad (V–I authentic, IV–I
plagal, iv–I minor plagal), plus a half cadence when a section stops on V.
Chord sheets don't mark phrase endings, so a resolution in the middle of a
line counts too.
"""

from __future__ import annotations

from caspian.models.analysis import Cadence
from caspian.models.chord import Chord, ChordQuality
from caspian.models.key import Key
from caspian.theory.scales import is_diatonic

TONIC = "tonic"
SUBDOMINANT = "subdominant"
DOMINANT = "dominant"

_MAJOR_FAMILY = {
    ChordQuality.MAJOR, ChordQuality.DOMINANT7, ChordQuality.MAJOR7, ChordQuality.MAJOR6,
}
_MINOR_FAMILY = {ChordQuality.MINOR, ChordQuality.MINOR7, ChordQuality.MINOR6, ChordQuality.MINOR_MAJOR7}
_DOMINANT_SHAPES = {
    ChordQuality.MAJOR, ChordQuality.DOMINANT7, ChordQuality.DOMINANT7SUS4,
    ChordQuality.SUSPENDED4, ChordQuality.AUGMENTED,
}

# Semitones above the tonic → function, for chords whose root is on the scale.
_BY_DEGREE = {1: TONIC, 3: TONIC, 6: TONIC, 2: SUBDOMINANT, 4: SUBDOMINANT, 5: DOMINANT, 7: DOMINANT}
# Chromatic roots (semitones above the tonic) that borrowed chords commonly sit on.
_CHROMATIC = {
    1: SUBDOMINANT,   # bII (Neapolitan): a predominant
    3: TONIC,         # bIII
    8: SUBDOMINANT,   # bVI
    10: SUBDOMINANT,  # bVII
}


def harmonic_function(chord: Chord, key: Key, secondary_dominant: str | None = None) -> str | None:
    """The chord's function in the key, or None when it has no clear one."""
    if secondary_dominant:
        # An applied dominant: dominant function, aimed at another chord.
        return DOMINANT
    if chord.quality in (ChordQuality.DIMINISHED, ChordQuality.DIMINISHED7):
        # A diminished chord is a leading-tone chord: it pulls up a half step
        # to the chord it serves (vii° → I, #i°7 → ii).
        return DOMINANT
    leading_tone = (key.root + 11) % 12
    degree = _degree(chord.root, key)
    if degree is None:
        return _CHROMATIC.get((chord.root - key.root) % 12)
    fn = _BY_DEGREE[degree]
    if (
        fn == DOMINANT
        and not is_diatonic(chord, key)
        and key.mode == "major"
        and leading_tone not in chord.pitches
    ):
        # Minor v or a borrowed chord on vii with no leading tone: no pull home.
        return SUBDOMINANT
    if chord.quality == ChordQuality.HALF_DIMINISHED and leading_tone in chord.pitches:
        return DOMINANT
    return fn


def detect_cadences(chords: list[Chord], key: Key) -> list[Cadence]:
    """Resolutions into the tonic triad, and a half cadence at the section's end."""
    cadences: list[Cadence] = []
    tonic = key.root
    is_major_key = key.mode == "major"
    home = "I" if is_major_key else "i"
    for i in range(1, len(chords)):
        a, b = chords[i - 1], chords[i]
        if a.symbol == b.symbol or b.root != tonic or not _is_tonic_triad(b, key):
            continue
        interval = (a.root - tonic) % 12
        kind = numerals = None
        if interval == 7 and a.quality in _DOMINANT_SHAPES:
            kind = "authentic"
            numerals = ("V7" if a.quality == ChordQuality.DOMINANT7 else "V") + "–"
            if not is_major_key and b.quality in _MAJOR_FAMILY:
                numerals += "I (major tonic: Picardy third)"
            else:
                numerals += home
        elif interval == 11 and a.quality in (ChordQuality.DIMINISHED, ChordQuality.DIMINISHED7, ChordQuality.HALF_DIMINISHED):
            kind, numerals = "authentic", f"vii°–{home}"
        elif interval == 5 and a.quality in _MAJOR_FAMILY:
            kind, numerals = "plagal", f"IV–{home}"
        elif interval == 5 and a.quality in _MINOR_FAMILY:
            kind = "minor_plagal" if is_major_key else "plagal"
            numerals = f"iv–{home}"
        if kind and numerals:
            cadences.append(Cadence(kind, f"{a.symbol} → {b.symbol}: {numerals}", i, numerals))
    # A progression played twice resolves the same way twice: report it once.
    seen: set[str] = set()
    cadences = [c for c in cadences if not (c.detail in seen or seen.add(c.detail))]
    if chords:
        last = chords[-1]
        if (last.root - tonic) % 12 == 7 and last.quality in _DOMINANT_SHAPES:
            cadences.append(Cadence("half", f"Ends on {last.symbol}: V", len(chords) - 1, "V"))
    return cadences


def _degree(root: int, key: Key) -> int | None:
    for i, p in enumerate(key.scale_pitches):
        if p == root:
            return i + 1
    return None


def _is_tonic_triad(chord: Chord, key: Key) -> bool:
    if key.mode == "major":
        return chord.quality in _MAJOR_FAMILY - {ChordQuality.DOMINANT7}
    # In minor, a major tonic is the Picardy third: still a resolution.
    return chord.quality in (_MINOR_FAMILY | {ChordQuality.MAJOR})
