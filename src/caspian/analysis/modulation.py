"""Key changes between sections, and the pivot chord that smooths one.

In a common-chord (pivot-chord) modulation, a chord that belongs to both keys
sits at the seam and is heard in both: in "Life On Mars?" the Gm is vi in Bb
and ii in F (https://en.wikipedia.org/wiki/Common_chord_(music)).
"""

from __future__ import annotations

from caspian.analysis.chromatic_mediant import triads_are_chromatic_mediants
from caspian.analysis.roman_numerals import assign_roman_numeral
from caspian.models.analysis import KeyChange
from caspian.models.chord import Chord
from caspian.models.key import Key
from caspian.theory.scales import is_diatonic

# How many chords on each side of the seam to look at for a pivot.
_SEAM = 2


def _is_major(key: Key) -> bool:
    return (key.scale_pitches[2] - key.root) % 12 == 4


def key_relation(a: Key, b: Key) -> str:
    """How key b relates to key a."""
    up = (b.root - a.root) % 12
    a_major, b_major = _is_major(a), _is_major(b)
    if up == 0 and a_major != b_major:
        return "parallel"
    if set(a.scale_pitches) == set(b.scale_pitches):
        return "relative"
    if a_major == b_major and up == 7:
        return "dominant"
    if a_major == b_major and up == 5:
        return "subdominant"
    if a_major == b_major and triads_are_chromatic_mediants(a.root, b.root, a_major):
        return "chromatic_mediant"
    return "other"


def describe_key_change(
    from_key: Key, to_key: Key, before: list[Chord], after: list[Chord],
) -> KeyChange:
    """Relation between the keys, and a pivot chord at the seam if there is one.

    The pivot is searched from the seam outwards: the last chords of the
    section before, then the first chords of the new one.
    """
    change = KeyChange(from_key=from_key, to_key=to_key, relation=key_relation(from_key, to_key))
    candidates = list(reversed(before[-_SEAM:])) + after[:_SEAM]
    for chord in candidates:
        if is_diatonic(chord, from_key) and is_diatonic(chord, to_key):
            change.pivot_symbol = chord.symbol
            change.pivot_from_numeral = assign_roman_numeral(chord, from_key)
            change.pivot_to_numeral = assign_roman_numeral(chord, to_key)
            break
    return change
