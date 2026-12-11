"""The circle of fifths: the twelve keys ordered so neighbours share all but one note.

Going clockwise each key is a perfect fifth (7 semitones) above the one before:
C, G, D, A, E, B, F#/Gb, Db, Ab, Eb, Bb, F
(https://en.wikipedia.org/wiki/Circle_of_fifths). Keys close on the circle share
most of their notes; keys far apart share few. Three keys a major third apart sit
four steps from each other, so on the circle they make an equilateral triangle,
the drawing Coltrane used for "Giant Steps"
(https://www.everythingjazz.com/story/circle-of-fifths-the-harmony-of-john-coltranes-giant-steps-explained/).
"""

from __future__ import annotations


def position(pitch_class: int) -> int:
    """Clockwise steps from C on the circle (C=0, G=1, D=2, ..., F=11)."""
    # 7 is its own inverse mod 12 (7 * 7 = 49 = 4 * 12 + 1).
    return (pitch_class * 7) % 12


def pitch_at(step: int) -> int:
    """The pitch class at a position on the circle."""
    return (step * 7) % 12


def distance(a: int, b: int) -> int:
    """Fewest steps between two keys' tonics on the circle (0 to 6)."""
    d = (position(b) - position(a)) % 12
    return min(d, 12 - d)


def is_major_third_cycle(roots: set[int] | frozenset[int]) -> frozenset[int] | None:
    """Three roots a major third apart among `roots` (an augmented triad), if any.

    Returns the three pitch classes, or None. A major third is 4 semitones, so
    the three split the octave into equal parts: r, r+4, r+8.
    """
    for r in sorted(roots):
        trio = frozenset({r, (r + 4) % 12, (r + 8) % 12})
        if trio <= roots:
            return trio
    return None
