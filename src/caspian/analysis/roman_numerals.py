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
        written = _flat_written_degree(chord, key)
        if written is not None:
            degree, accidental = written, "b"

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

    no_third = {ChordQuality.SUSPENDED4: "sus4", ChordQuality.SUSPENDED2: "sus2"}
    if chord.is_power or chord.quality in no_third:
        # No third: take the case of the key's own triad on that degree
        # (E5 in E minor is i5, G5 is III5; Esus4 in E minor is isus4, as
        # Hooktheory writes Livin' on a Prayer's verse:
        # https://hooktheory.com/theorytab/view/bon-jovi/living-on-a-prayer).
        # The dominant of a minor key is major (harmonic minor), so V5, not v5.
        minor_degree = accidental == "" and degree != 5 and (
            (key.scale_pitches[(degree + 1) % 7] - key.scale_pitches[degree - 1]) % 12 == 3)
        numeral = numeral.lower() if minor_degree else numeral.upper()
        return accidental + numeral + ("5" if chord.is_power else no_third[chord.quality])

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


_LETTERS = "CDEFGAB"


def _flat_written_degree(chord: Chord, key: Key) -> int | None:
    """Degree named by a flat-spelled root, e.g. Bb in E minor -> 5 (bV).

    A Roman numeral follows the root's letter: Bb is a lowered B, the fifth
    degree of E, so it is bV, not #IV (see Open Music Theory, "Roman
    numerals"). This applies to the tritone only. Only flat spellings are trusted, because chord sites write
    sharps for flats all the time (D# for Eb in C), and leading-tone
    diminished chords keep their sharp convention.
    """
    if chord.quality in _LEADING_TONE_QUALITIES:
        return None
    if (chord.root - key.root) % 12 != 6:
        # Only the tritone is a real choice (#IV or bV): every other chromatic
        # root has one standard name (bII, bIII, bVI, bVII; #III, #VI, #VII in
        # minor), and a flat spelling of those is usually a site's habit.
        return None
    name = chord.root_name or ""
    if len(name) != 2 or name[1] != "b" or not key.root_name:
        return None
    try:
        degree = (_LETTERS.index(name[0]) - _LETTERS.index(key.root_name[0])) % 7 + 1
    except ValueError:
        return None
    if degree > len(key.scale_pitches):
        return None
    if (key.scale_pitches[degree - 1] - chord.root) % 12 != 1:
        return None
    return degree


def _fallback_numeral(chord: Chord, interval: int) -> str:
    """Generate a roman numeral when chord root isn't near any scale degree."""
    # Simple fallback based on semitone interval
    numeral = f"[{interval}]"
    if chord.quality in (ChordQuality.MINOR, ChordQuality.MINOR7, ChordQuality.MINOR_MAJOR7):
        return numeral.lower()
    return numeral
