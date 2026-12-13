"""Scale library, diatonic chord builder, and membership tests.

Supports 8 scale types from the spec: natural minor, harmonic minor,
melodic minor, dorian, phrygian, phrygian dominant, major, mixolydian.
"""

from __future__ import annotations

from caspian.models.chord import Chord, ChordQuality, QUALITY_INTERVALS
from caspian.models.key import Key, SCALES
from caspian.theory.pitch import note_name


def build_scale(root: int, mode: str) -> list[int]:
    """Build absolute pitch classes for a scale.

    Returns list of 7 pitch classes.
    """
    intervals = SCALES[mode]
    return [(root + i) % 12 for i in intervals]


def _triad_quality(intervals: tuple[int, int]) -> ChordQuality:
    """Determine triad quality from (third_interval, fifth_interval) above root."""
    third, fifth = intervals
    if third == 4 and fifth == 7:
        return ChordQuality.MAJOR
    if third == 3 and fifth == 7:
        return ChordQuality.MINOR
    if third == 3 and fifth == 6:
        return ChordQuality.DIMINISHED
    if third == 4 and fifth == 8:
        return ChordQuality.AUGMENTED
    return ChordQuality.MAJOR  # fallback


def build_diatonic_triads(key: Key) -> dict[int, tuple[int, ChordQuality]]:
    """Build diatonic triads for each degree of a key.

    Returns {degree (1-7): (root_pitch, quality)}.
    """
    pitches = list(key.scale_pitches)
    result: dict[int, tuple[int, ChordQuality]] = {}
    for i in range(7):
        root = pitches[i]
        third = pitches[(i + 2) % 7]
        fifth = pitches[(i + 4) % 7]
        third_interval = (third - root) % 12
        fifth_interval = (fifth - root) % 12
        quality = _triad_quality((third_interval, fifth_interval))
        result[i + 1] = (root, quality)
    return result


_SUS_AND_ADDED = frozenset({
    ChordQuality.SUSPENDED2, ChordQuality.SUSPENDED4, ChordQuality.DOMINANT7SUS4,
})

_SEVENTHS_AND_SIXTHS = frozenset({
    ChordQuality.MAJOR7, ChordQuality.DOMINANT7, ChordQuality.MINOR7,
    ChordQuality.HALF_DIMINISHED, ChordQuality.MAJOR6, ChordQuality.MINOR6,
    ChordQuality.MINOR_MAJOR7,
})


def is_diatonic(chord: Chord, key: Key) -> bool:
    """Check if a chord is diatonic in the given key.

    A chord is diatonic if its root is a scale degree AND its quality matches
    the diatonic triad built on that degree.
    """
    if chord.root not in key.scale_pitches:
        return False
    # A seventh or sixth chord whose notes are all in the scale is diatonic
    # (Cmaj7 and G7 in C; Imaj7, ii7, V7 are the key's own seventh chords).
    if chord.quality in _SEVENTHS_AND_SIXTHS and set(chord.pitches) <= set(key.scale_pitches):
        return True
    # A sus or add chord has no third, or adds a colour note, so it has no
    # triad quality to match: it is diatonic when every note is in the scale
    # (Asus4 = A D E in D major, Dsus4 = D G A in E minor).
    if chord.quality in _SUS_AND_ADDED and set(chord.pitches) <= set(key.scale_pitches):
        return True
    # A power chord (root and fifth) is diatonic when both notes are in the scale.
    if chord.is_power:
        return set(chord.pitches) <= set(key.scale_pitches)
    diatonic = build_diatonic_triads(key)
    for _degree, (root, quality) in diatonic.items():
        if root == chord.root and quality == chord.quality:
            return True
        # Allow minor7 to match minor degree
        if root == chord.root and quality == ChordQuality.MINOR and chord.quality == ChordQuality.MINOR7:
            return True
        # A minor-major seventh on a minor degree keeps the degree's triad; its
        # major seventh is the raised leading note (harmonic minor's i) or a
        # passing note in a line cliché (Am Am(maj7) Am7 Am6), so it reads as i.
        if root == chord.root and quality == ChordQuality.MINOR and chord.quality == ChordQuality.MINOR_MAJOR7:
            return True
        # Allow half-diminished to match diminished degree
        if root == chord.root and quality == ChordQuality.DIMINISHED and chord.quality == ChordQuality.HALF_DIMINISHED:
            return True
    return False


def degree_of(chord_root: int, key: Key) -> int | None:
    """Return the scale degree (1-7) of a pitch in a key, or None if not in scale."""
    for i, pitch in enumerate(key.scale_pitches):
        if pitch == chord_root:
            return i + 1
    return None
