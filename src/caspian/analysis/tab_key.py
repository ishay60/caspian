"""A key for a sheet that has tablature but no chords: guessed from its notes.

The Krumhansl-Schmuckler method: count how much each of the twelve pitch
classes is played, and pick the major or minor key whose Krumhansl-Kessler
profile (how well each degree fits a key, from listening tests) correlates
best with the counts. Profiles: C. L. Krumhansl, "Cognitive Foundations of
Musical Pitch" (Oxford University Press, 1990), p. 30, as used in MuseScore's
keyfinder and partitura. It is an estimate, and the API says so.
"""

from __future__ import annotations

from statistics import correlation

_MAJOR = (6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88)
_MINOR = (6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17)
_MAJOR_NAMES = ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
_MINOR_NAMES = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "G#", "A", "Bb", "B")
_MIN_NOTES = 12   # fewer notes than this say too little


def estimate_key(midis: list[int]) -> str | None:
    """The best-fitting key for these notes as a key string ("G", "Em"), or None."""
    if len(midis) < _MIN_NOTES:
        return None
    counts = [0] * 12
    for m in midis:
        counts[m % 12] += 1
    if len({c for c in counts}) < 2:
        return None
    best: tuple[float, str] | None = None
    for root in range(12):
        rotated = counts[root:] + counts[:root]
        for profile, names, suffix in ((_MAJOR, _MAJOR_NAMES, ""), (_MINOR, _MINOR_NAMES, "m")):
            score = correlation(rotated, profile)
            if best is None or score > best[0]:
                best = (score, names[root] + suffix)
    return best[1] if best else None
