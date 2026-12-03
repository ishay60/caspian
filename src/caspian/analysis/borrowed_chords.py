"""Borrowed chord detection.

A borrowed chord is one that isn't diatonic in the primary key but IS diatonic
in a parallel mode (same root, different scale).

A chord usually fits several parallel modes (D major in A minor fits A Dorian,
A melodic minor, A major and A Mixolydian), so the sources are ranked with the
likeliest first:

- Major keys borrow mostly from the parallel natural minor: "Mixture is more
  common in major keys (borrowing from the parallel minor)"
  (https://viva.pressbooks.pub/openmusictheory/chapter/modal-mixture/), and
  "The Aeolian mode (parallel natural minor) is by far the most common source
  for borrowed chords in popular music"
  (https://www.fachords.com/borrowed-chords/). Mixolydian comes next, and
  leads for the bVII chord itself, since "bVII is from Mixolydian"
  (https://en.wikipedia.org/wiki/Borrowed_chord).
- Minor keys: the raised 7th of harmonic minor first (V, vii°), then the major
  IV from Dorian ("borrowing the major IV from Dorian mode", fachords.com),
  then the parallel major, the source of the Picardy third
  (https://en.wikipedia.org/wiki/Borrowed_chord).

Modes not in the home key's list, and home keys without a list, fall back to
the parallel mode with the fewest scale notes changed from the home key.
"""

from __future__ import annotations

from caspian.models.chord import Chord
from caspian.models.key import Key, SCALES
from caspian.theory.scales import is_diatonic

# Friendly display names for modes
_MODE_NAMES: dict[str, str] = {
    "natural_minor": "Natural Minor",
    "harmonic_minor": "Harmonic Minor",
    "melodic_minor": "Melodic Minor",
    "dorian": "Dorian",
    "phrygian": "Phrygian",
    "phrygian_dominant": "Phrygian Dominant",
    "major": "Major",
    "mixolydian": "Mixolydian",
}

# Likeliest source modes per home mode, most likely first (see module docstring).
_PREFERENCE: dict[str, list[str]] = {
    "major": [
        "natural_minor", "mixolydian", "dorian", "harmonic_minor",
        "melodic_minor", "phrygian", "phrygian_dominant",
    ],
    "natural_minor": [
        "harmonic_minor", "dorian", "major", "melodic_minor",
        "mixolydian", "phrygian", "phrygian_dominant",
    ],
}

# Confidence of the likeliest source, and of each less likely alternative.
TOP_CONFIDENCE = 0.95
_ALT_CONFIDENCES = (0.6, 0.5, 0.4)
_MIN_ALT_CONFIDENCE = 0.3


def mode_display_name(mode: str) -> str:
    return _MODE_NAMES.get(mode, mode)


def _notes_changed(home: str, other: str) -> int:
    """How many scale degrees differ between two modes on the same root."""
    return sum(a != b for a, b in zip(SCALES[home], SCALES[other]))


def _preference(chord: Chord, key: Key) -> list[str]:
    prefs = _PREFERENCE.get(key.mode, [])
    # The bVII triad in a major key reads as Mixolydian before natural minor.
    if key.mode == "major" and chord.root % 12 == (key.root + 10) % 12:
        prefs = ["mixolydian"] + [m for m in prefs if m != "mixolydian"]
    return prefs


def _rank_key(home: str, prefs: list[str], mode: str) -> tuple[int, int, int]:
    listed = mode in prefs
    return (
        0 if listed else 1,
        prefs.index(mode) if listed else 0,
        _notes_changed(home, mode),
    )


def rank_source_modes(chord: Chord, key: Key) -> list[str]:
    """Parallel modes (internal names) the chord is diatonic in, likeliest first.

    Empty if the chord is diatonic in the key itself.
    """
    if is_diatonic(chord, key):
        return []
    fits = [
        mode for mode in SCALES
        if mode != key.mode and is_diatonic(chord, Key.from_name(key.root_name, mode))
    ]
    prefs = _preference(chord, key)
    # SCALES order is the final tie-break, since sorted() is stable.
    return sorted(fits, key=lambda m: _rank_key(key.mode, prefs, m))


def source_confidence(rank: int) -> float:
    """Confidence for the source at this rank (0 = likeliest)."""
    if rank == 0:
        return TOP_CONFIDENCE
    if rank - 1 < len(_ALT_CONFIDENCES):
        return _ALT_CONFIDENCES[rank - 1]
    return _MIN_ALT_CONFIDENCE


def detect_borrowed_chord(chord: Chord, key: Key) -> list[str]:
    """Detect if a chord is borrowed from a parallel mode.

    Returns the display names of the modes the chord could be borrowed from,
    likeliest first. Empty list if chord is diatonic or not found in any
    parallel mode.
    """
    return [mode_display_name(m) for m in rank_source_modes(chord, key)]
