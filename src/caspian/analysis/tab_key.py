"""A key for a sheet that has tablature but no chords: guessed from its notes.

The Krumhansl-Schmuckler method: count how much each of the twelve pitch
classes is played, and pick the major or minor key whose profile (how much
each degree is played in that kind of key) correlates best with the counts.

The profiles are averages over 1,328 guitar parts from Guitar Pro
transcriptions whose song starts and ends on the same chord (taken as the
tonic), not the Krumhansl-Kessler listening-test profiles. On 353 held-out
songs, in 8-bar excerpts like a pasted tab, they found the key 56% of the
time against 51% (better on 81 excerpts, worse on 28; minor keys 69% vs 56%);
over whole songs the two were even (70% vs 68%, not significant).
2026-12-13. It is an estimate, and the API says so.
"""

from __future__ import annotations

from statistics import correlation

_MAJOR = (.2383, .0065, .0946, .0224, .1308, .1114, .0098, .1892, .0163, .0956, .0319, .0532)
_MINOR = (.2229, .0114, .0852, .1609, .0057, .1053, .0091, .1827, .0783, .0139, .1047, .0200)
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
