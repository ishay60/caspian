"""Deceptive resolution detection.

A deceptive resolution occurs when a dominant-function chord (V, V7, secondary dominant,
or any chord with dominant 7th quality) resolves to something other than its expected target.

Only flag chords that actually FUNCTION as dominants, not just any major chord.
"""

from __future__ import annotations

from caspian.models.chord import Chord, ChordQuality
from caspian.models.key import Key
from caspian.analysis.secondary_dominants import is_dorian_four
from caspian.theory.pitch import note_name_in_key

_MINOR_FAMILY = frozenset({
    ChordQuality.MINOR, ChordQuality.MINOR7, ChordQuality.MINOR6, ChordQuality.MINOR_MAJOR7,
})

_DOMINANT_QUALITIES = frozenset({
    ChordQuality.MAJOR,
    ChordQuality.DOMINANT7,
})


def detect_deceptive_resolution(
    chord: Chord,
    next_chord: Chord | None,
    key: Key,
) -> str | None:
    """Detect deceptive resolution.

    Only checks chords that function as dominants:
    - V or V7 of the key
    - Chords with dominant 7th quality (incl. secondary dominants V7/x)

    Returns a description string or None.
    """
    if next_chord is None:
        return None

    # The same root again (A → A7, A7 → Asus4) hasn't resolved anywhere yet.
    if next_chord.root == chord.root:
        return None

    if chord.quality not in _DOMINANT_QUALITIES:
        return None

    # Check if this chord functions as a dominant
    if not _is_dominant_function(chord, key):
        return None

    # The Dorian IV7 of a minor key (D7 in A minor, "Oye Como Va") is not a
    # dominant unless it goes to bVII, so moving elsewhere dodges nothing.
    if is_dorian_four(chord, key):
        return None

    # Expected resolution target: down a perfect 5th
    expected_target = (chord.root + 5) % 12

    if next_chord.root == expected_target:
        return None  # Normal resolution

    # A deceptive resolution puts a stand-in where the tonic was expected:
    # V → vi (VI in minor), a step above the dominant; V → bVI; or V → IV
    # (https://musictheory.pugetsound.edu/mt21c/cadences.html,
    # https://en.wikipedia.org/wiki/Cadence#Interrupted_(deceptive)_cadence).
    # Any other move (V → ii, V → iii, D7 → A7) is just a chord change.
    step = (next_chord.root - chord.root) % 12
    if step not in (1, 2, 10):
        return None
    # A dominant seventh a whole step below a major chord is the backdoor
    # dominant: bVII7 -> I (Db7 -> Ebmaj7 in "Misty", Ab7 -> Bbmaj7 in "Stella
    # by Starlight"). It resolves home through the back door, it doesn't dodge
    # (https://en.wikipedia.org/wiki/Backdoor_progression).
    if is_backdoor_resolution(chord, next_chord):
        return None
    # V → IV with a major IV is the blues turnaround (E7 → D7 in A) and the
    # rock "backwards" move (D → C in G), not a resolution that was dodged.
    # V → iv in a minor key (E → Dm in A minor) still reads as one.
    if step == 10 and next_chord.quality not in _MINOR_FAMILY:
        return None

    expected_name = note_name_in_key(expected_target, key.scale_pitches, key.mode, key_root_name=key.root_name)
    return (
        f"Deceptive: {chord.symbol} expected → {expected_name}, "
        f"got → {next_chord.symbol}"
    )


_MAJOR_TONIC_FAMILY = frozenset({
    ChordQuality.MAJOR, ChordQuality.MAJOR7, ChordQuality.MAJOR6,
})


def is_backdoor_resolution(chord: Chord, next_chord: Chord | None) -> bool:
    """A dominant seventh moving up a whole step to a major chord: bVII7 -> I."""
    return (
        next_chord is not None
        and chord.quality == ChordQuality.DOMINANT7
        and (next_chord.root - chord.root) % 12 == 2
        and next_chord.quality in _MAJOR_TONIC_FAMILY
    )


def _is_dominant_function(chord: Chord, key: Key) -> bool:
    """Check if a chord has dominant function in the key."""
    # Dominant 7th quality always has dominant function
    if chord.quality == ChordQuality.DOMINANT7:
        return True

    # V of the key (root is a perfect 5th above key root)
    v_root = (key.root + 7) % 12  # 5th above key root
    if chord.root == v_root and chord.quality == ChordQuality.MAJOR:
        return True

    # A plain major triad elsewhere (I/IV in major, III/VI/VII in minor, a
    # Dorian IV, a chromatic triad) is not heard as a dominant unless it
    # actually resolves down a 5th, so it can't resolve "deceptively".
    return False
