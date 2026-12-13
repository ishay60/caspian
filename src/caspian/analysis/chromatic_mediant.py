"""Chromatic mediants.

Two chords are chromatic mediants when their roots are a major or minor third
apart, they have the same quality (both major or both minor), and they share
one note (https://en.wikipedia.org/wiki/Chromatic_mediant). In C major, E major
and Ab major are chromatic mediants of the tonic. The diatonic mediants (C and
Em, C and Am) share two notes; losing one makes the move sound bigger.
"""

from __future__ import annotations

from caspian.models.analysis import AnalysisInterpretation
from caspian.models.chord import Chord, ChordQuality
from caspian.models.key import Key
from caspian.theory.pitch import note_name_in_key

_MAJOR = {ChordQuality.MAJOR, ChordQuality.DOMINANT7, ChordQuality.MAJOR7, ChordQuality.MAJOR6}
_MINOR = {ChordQuality.MINOR, ChordQuality.MINOR7, ChordQuality.MINOR6, ChordQuality.MINOR_MAJOR7}

_INTERVAL_NAMES = {3: "a minor third", 4: "a major third", 8: "a major third", 9: "a minor third"}


def _triad(root: int, major: bool) -> frozenset[int]:
    return frozenset({root % 12, (root + (4 if major else 3)) % 12, (root + 7) % 12})


def _family(chord: Chord) -> str | None:
    if chord.quality in _MAJOR:
        return "major"
    if chord.quality in _MINOR:
        return "minor"
    return None


def triads_are_chromatic_mediants(root_a: int, root_b: int, major: bool) -> frozenset[int] | None:
    """The shared note if two same-quality triads are chromatic mediants, else None."""
    if (root_b - root_a) % 12 not in _INTERVAL_NAMES:
        return None
    shared = _triad(root_a, major) & _triad(root_b, major)
    return shared if len(shared) == 1 else None


def chromatic_mediant_interpretation(
    chord: Chord, prev: Chord | None, key: Key, is_diatonic: bool,
) -> AnalysisInterpretation | None:
    """Explain a chord that is a chromatic mediant of the previous chord or of the tonic."""
    fam = _family(chord)
    if fam is None:
        return None
    major = fam == "major"

    def spell(p: int) -> str:
        return note_name_in_key(p, key.scale_pitches, key.mode, key_root_name=key.root_name)

    if prev is not None and prev.root != chord.root and _family(prev) == fam:
        shared = triads_are_chromatic_mediants(prev.root, chord.root, major)
        if shared:
            gap = _INTERVAL_NAMES[(chord.root - prev.root) % 12]
            return AnalysisInterpretation(
                type="chromatic_mediant",
                detail=f"Chromatic mediant of {prev.symbol}: roots {gap} apart, sharing only {spell(next(iter(shared)))}",
                confidence=0.8,
            )

    # Against the tonic: only for chords from outside the key.
    tonic_major = key.mode == "major"
    if not is_diatonic and major == tonic_major and chord.root != key.root:
        shared = triads_are_chromatic_mediants(key.root, chord.root, major)
        if shared:
            gap = _INTERVAL_NAMES[(chord.root - key.root) % 12]
            tonic = key.root_name + ("" if tonic_major else "m")
            return AnalysisInterpretation(
                type="chromatic_mediant",
                detail=f"Chromatic mediant of the tonic {tonic}: roots {gap} apart, sharing only {spell(next(iter(shared)))}",
                confidence=0.7,
            )
    return None
