"""Secondary dominant detection.

A secondary dominant is a major or dominant 7th chord whose root is a perfect 5th
above a diatonic chord's root. It functions as V/x where x is the target degree.
"""

from __future__ import annotations

from caspian.models.chord import Chord, ChordQuality
from caspian.models.key import Key
from caspian.theory.scales import degree_of, is_diatonic
from caspian.theory.pitch import note_name

# Qualities that can function as secondary dominants
_DOMINANT_QUALITIES = frozenset({
    ChordQuality.MAJOR,
    ChordQuality.DOMINANT7,
})


def detect_secondary_dominant(
    chord: Chord,
    next_chord: Chord | None,
    key: Key,
) -> str | None:
    """Detect if a chord is a secondary dominant (V/x).

    Returns a string like "V/v" or "V7/ii" if detected, None otherwise.
    Only considers chords that are NOT diatonic in the primary key.

    next_chord is the next *different* chord. A dominant 7th points to its
    target even when it doesn't go there (a deceptive move), but a plain
    major triad is a secondary dominant only if it actually resolves; D in
    A minor going to Am or C is the IV borrowed from Dorian, not V/VII.
    """
    if chord.quality not in _DOMINANT_QUALITIES:
        return None

    # If it's diatonic, it's not a *secondary* dominant
    if is_diatonic(chord, key):
        return None

    # The expected resolution target is down a perfect 5th (= up a perfect 4th)
    target_root = (chord.root + 5) % 12  # down a 5th

    target_degree = degree_of(target_root, key)
    if target_degree is None:
        return None
    if chord.quality == ChordQuality.MAJOR and (next_chord is None or next_chord.root != target_root):
        return None
    if is_dorian_four(chord, key) and (
        chord.quality == ChordQuality.MAJOR
        or next_chord is None or next_chord.root != target_root
    ):
        # A major IV triad in a minor key is Dorian colour even when it goes on
        # (https://en.wikipedia.org/wiki/Dorian_mode lists "Riders on the Storm" as E Dorian)
        # to bVII (Em A D C in "Riders on the Storm", E Dorian): only the IV7
        # that resolves is heard as V7/bVII.
        return None

    # A diminished triad can't be a key, so it isn't tonicized: no V/vii° in
    # major or V/ii° in minor (https://en.wikipedia.org/wiki/Secondary_chord).
    # Eb -> Ab in the "Light My Fire" intro (A major) is a run of fifths.
    from caspian.theory.scales import build_diatonic_triads
    if build_diatonic_triads(key)[target_degree][1] == ChordQuality.DIMINISHED:
        return None

    # Build the V/x label
    seven = "7" if chord.quality == ChordQuality.DOMINANT7 else ""
    target_numeral = _degree_numeral(target_degree, target_root, key)
    if (
        target_degree == 5 and key.mode == "natural_minor" and next_chord is not None
        and next_chord.root == target_root
        and next_chord.quality in (ChordQuality.MAJOR, ChordQuality.DOMINANT7)
    ):
        # Going to the major dominant of a minor key (B7 -> E7 in A minor,
        # "Shir LaShalom"), which Caspian labels V7: it is V7/V, not V7/v
        # (Wikipedia lists the minor-key targets as "III, iv, V, VI":
        # https://en.wikipedia.org/wiki/Secondary_chord).
        target_numeral = "V"
    return f"V{seven}/{target_numeral}"


def is_dorian_four(chord: Chord, key: Key) -> bool:
    """The major IV (IV7) of a minor key: the chord of the Dorian raised 6th.

    Am7 D7 in "Oye Como Va" is the A Dorian vamp i7-IV7
    (https://ethanhein.com/wp/2021/oye-como-va/). D7 doesn't point at G there;
    it is a V7/bVII only when it actually goes to bVII.
    """
    return (
        key.mode == "natural_minor"
        and chord.root == (key.root + 5) % 12
        and chord.quality in (ChordQuality.MAJOR, ChordQuality.DOMINANT7)
    )


def detect_deceptive_secondary(
    chord: Chord,
    next_chord: Chord | None,
    key: Key,
) -> str | None:
    """Detect if a secondary dominant resolves deceptively.

    Returns a description if the chord is a secondary dominant AND the next chord
    is NOT the expected target.
    """
    sec_dom = detect_secondary_dominant(chord, next_chord, key)
    if sec_dom is None or next_chord is None:
        return None

    target_root = (chord.root + 5) % 12
    if next_chord.root != target_root:
        return f"{sec_dom} → deceptive to {next_chord.symbol}"
    return None


def _degree_numeral(degree: int, root_pitch: int, key: Key) -> str:
    """Get a simple Roman numeral for a degree, lowercase if minor in key."""
    from caspian.theory.scales import build_diatonic_triads
    triads = build_diatonic_triads(key)
    _numerals = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII"}
    numeral = _numerals[degree]
    _, quality = triads[degree]
    if quality in (ChordQuality.MINOR, ChordQuality.DIMINISHED):
        numeral = numeral.lower()
    return numeral
