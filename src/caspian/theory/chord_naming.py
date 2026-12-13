"""Name a chord from the notes played: the reverse of parsing a chord symbol.

Stacked notes in a tab column are a chord voicing. Each of their pitch classes
is tried as the root against the chord shapes Caspian knows; a shape matches
when the notes are exactly its notes, or a seventh chord's notes without the
fifth ("jazz often omits the fifth of the chord",
https://en.wikipedia.org/wiki/Jazz_chord). The lowest note is the bass,
and a bass that isn't the root is written after a slash (C/E).
"""

from __future__ import annotations

from caspian.models.chord import ChordQuality, QUALITY_INTERVALS

_SUFFIX = {
    ChordQuality.MAJOR: "",
    ChordQuality.MINOR: "m",
    ChordQuality.DIMINISHED: "dim",
    ChordQuality.AUGMENTED: "aug",
    ChordQuality.DOMINANT7: "7",
    ChordQuality.MINOR7: "m7",
    ChordQuality.MAJOR7: "maj7",
    ChordQuality.HALF_DIMINISHED: "m7b5",
    ChordQuality.DIMINISHED7: "dim7",
    ChordQuality.SUSPENDED2: "sus2",
    ChordQuality.SUSPENDED4: "sus4",
    ChordQuality.DOMINANT7SUS4: "7sus4",
    ChordQuality.MINOR6: "m6",
    ChordQuality.MINOR_MAJOR7: "m(maj7)",
    ChordQuality.MAJOR6: "6",
}

# When two readings fit the same notes (C6 = Am7/C), prefer the root in the
# bass, then sevenths over sixths, then this order.
_PREFERENCE = [
    ChordQuality.MAJOR, ChordQuality.MINOR, ChordQuality.DOMINANT7, ChordQuality.MAJOR7,
    ChordQuality.MINOR7, ChordQuality.HALF_DIMINISHED, ChordQuality.DIMINISHED,
    ChordQuality.DIMINISHED7, ChordQuality.AUGMENTED, ChordQuality.MAJOR6, ChordQuality.MINOR6,
    ChordQuality.DOMINANT7SUS4, ChordQuality.SUSPENDED4, ChordQuality.SUSPENDED2,
    ChordQuality.MINOR_MAJOR7,
]

_SHARP = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
_FLAT = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]


# With no key to go by: flats for major and dominant roots on black keys
# (Bb7, Ebmaj7) and sharps for minor ones (C#m7, F#m), with F# either way.
_MAJOR_ROOTS = ["C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
_MINOR_ROOTS = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "G#", "A", "Bb", "B"]
_MINOR_QUALITIES = {
    ChordQuality.MINOR, ChordQuality.MINOR7, ChordQuality.MINOR6, ChordQuality.MINOR_MAJOR7,
    ChordQuality.HALF_DIMINISHED, ChordQuality.DIMINISHED, ChordQuality.DIMINISHED7,
}


def _spell(pc: int, flats: bool | None, quality: ChordQuality | None = None) -> str:
    if flats is None:
        table = _MINOR_ROOTS if quality in _MINOR_QUALITIES else _MAJOR_ROOTS
        return table[pc % 12]
    return (_FLAT if flats else _SHARP)[pc % 12]


def name_chord(midi_notes: list[int], prefer_flats: bool | None = None) -> str | None:
    """A chord symbol for notes played together, or None if they make no chord Caspian knows.

    prefer_flats: True or False when the key says how to spell; None to guess
    from the chord's quality.

    Needs at least three different notes (B–D#–A, root, third and seventh,
    reads as B7).
    """
    if not midi_notes:
        return None
    pcs = frozenset(n % 12 for n in midi_notes)
    if len(pcs) < 3:
        return None
    bass = min(midi_notes) % 12
    best: tuple[tuple[int, int, int], int, ChordQuality] | None = None
    for root in pcs:
        for quality, intervals in QUALITY_INTERVALS.items():
            full = frozenset((root + i) % 12 for i in intervals)
            no_fifth = full - {(root + 7) % 12} if 7 in intervals and len(intervals) >= 4 else None
            if pcs != full and pcs != no_fifth:
                continue
            rank = (
                0 if root == bass else 1,
                0 if pcs == full else 1,
                _PREFERENCE.index(quality),
            )
            if best is None or rank < best[0]:
                best = (rank, root, quality)
    if best is None:
        return None
    _, root, quality = best
    symbol = _spell(root, prefer_flats, quality) + _SUFFIX[quality]
    if bass != root:
        symbol += "/" + _spell(bass, prefer_flats if prefer_flats is not None else True)
    return symbol
