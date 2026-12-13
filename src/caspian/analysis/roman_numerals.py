"""Roman numeral assignment for chords in a key."""

from __future__ import annotations

from caspian.models.chord import Chord, ChordQuality
from caspian.models.key import Key
from caspian.theory.intervals import interval_semitones
from caspian.theory.pitch import note_name

_DEGREE_NUMERALS = {
    1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII",
}

# Accidentals for roots that aren't scale degrees
_ACCIDENTALS = {
    -1: "b", 1: "#",
}


def assign_roman_numeral(chord: Chord, key: Key) -> str:
    """Assign a Roman numeral to a chord in the given key.

    Returns strings like "i", "V", "bVI", "#iv°", "V7", etc.
    """
    # Find the interval from key root to chord root
    interval = (chord.root - key.root) % 12

    # Try to find the scale degree
    degree = None
    accidental = ""
    for i, pitch in enumerate(key.scale_pitches):
        if pitch == chord.root:
            degree = i + 1
            break

    if degree is None:
        # Not a scale degree: name it from the degree a half step away.
        sharp = flat = None
        for i, pitch in enumerate(key.scale_pitches):
            diff = (chord.root - pitch) % 12
            if diff == 1 and sharp is None:  # one semitone above a scale degree
                sharp = i + 1
            if diff == 11 and flat is None:  # one semitone below a scale degree
                flat = i + 1
        degree, accidental = _pick_chromatic_spelling(chord, key, sharp, flat)

    if degree is None:
        # Fallback: use interval-based naming
        return _fallback_numeral(chord, interval)

    numeral = _DEGREE_NUMERALS[degree]

    # Case: lowercase for minor/diminished, uppercase for major/dominant/augmented
    if chord.quality in (
        ChordQuality.MINOR, ChordQuality.MINOR7, ChordQuality.MINOR6, ChordQuality.MINOR_MAJOR7,
        ChordQuality.DIMINISHED, ChordQuality.HALF_DIMINISHED, ChordQuality.DIMINISHED7,
    ):
        numeral = numeral.lower()

    # Quality suffixes
    suffix = ""
    if chord.quality == ChordQuality.DIMINISHED:
        suffix = "°"
    elif chord.quality == ChordQuality.HALF_DIMINISHED:
        suffix = "ø7"
    elif chord.quality == ChordQuality.DIMINISHED7:
        suffix = "°7"
    elif chord.quality == ChordQuality.AUGMENTED:
        suffix = "+"
    elif chord.quality == ChordQuality.DOMINANT7:
        suffix = "7"
    elif chord.quality == ChordQuality.MINOR7:
        suffix = "7"
    elif chord.quality == ChordQuality.MAJOR7:
        suffix = "maj7"
    elif chord.quality == ChordQuality.DOMINANT7SUS4:
        suffix = "7sus4"
    elif chord.quality == ChordQuality.MAJOR6:
        suffix = "6"
    elif chord.quality == ChordQuality.MINOR6:
        suffix = "6"
    elif chord.quality == ChordQuality.MINOR_MAJOR7:
        suffix = "(maj7)"

    return accidental + numeral + suffix


_LEADING_TONE_QUALITIES = (
    ChordQuality.DIMINISHED, ChordQuality.DIMINISHED7, ChordQuality.HALF_DIMINISHED,
)


def _pick_chromatic_spelling(
    chord: Chord, key: Key, sharp: int | None, flat: int | None,
) -> tuple[int | None, str]:
    """Choose between #x and bx for a chromatic root.

    Convention: in a major key, chords borrowed from the parallel minor sit on
    flat degrees (bII, bIII, bVI, bVII), the tritone is #IV, and diminished
    chords leading up a half step are sharp (#iv°7 → V, #i°7 → ii). A minor
    key borrows its raised degrees from the parallel major and melodic minor
    (#III, #VI, #VII) but keeps the Neapolitan bII. The first match used to
    win, so Ab in Bb came out #VI instead of bVI.
    """
    if sharp is None or flat is None:
        return (sharp, "#") if sharp is not None else (flat, "b" if flat is not None else "")
    above_tonic = (chord.root - key.root) % 12
    if chord.quality in _LEADING_TONE_QUALITIES:
        prefer_sharp = True
    elif (key.scale_pitches[2] - key.root) % 12 == 4:  # major-third modes
        prefer_sharp = above_tonic in (6, 11)
    else:
        prefer_sharp = above_tonic != 1
    return (sharp, "#") if prefer_sharp else (flat, "b")


def _fallback_numeral(chord: Chord, interval: int) -> str:
    """Generate a roman numeral when chord root isn't near any scale degree."""
    # Simple fallback based on semitone interval
    numeral = f"[{interval}]"
    if chord.quality in (ChordQuality.MINOR, ChordQuality.MINOR7, ChordQuality.MINOR_MAJOR7):
        return numeral.lower()
    return numeral
