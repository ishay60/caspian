"""Key detection from chord progressions.

Uses user-provided key as override, with auto-detect as fallback.
Auto-detect scores each key on: share of diatonic chords, share of tonic
chords, first/last chord on the tonic, and V→I cadences (see _auto_detect_key).
"""

from __future__ import annotations

from collections import Counter
from itertools import pairwise

from caspian.models.chord import Chord, ChordQuality
from caspian.models.key import Key
from caspian.theory.pitch import note_name
from caspian.theory.scales import is_diatonic


def detect_key(
    chords: list[Chord],
    user_key: str | None = None,
    user_mode: str | None = None,
) -> Key:
    """Detect or validate the key of a chord progression.

    If user_key is provided, use it as the override.
    Otherwise, auto-detect from the chords.
    """
    if user_key:
        root_name = user_key.rstrip("m")  # Handle "Am" → "A"
        mode = user_mode or _guess_mode_from_key_string(user_key)
        return Key.from_name(root_name, mode)

    return _auto_detect_key(chords)


def _guess_mode_from_key_string(key_str: str) -> str:
    """Guess mode from a key string like 'Am', 'C', 'Dm'."""
    key_str = key_str.strip()
    if key_str.endswith("m") and not key_str.endswith("#m"):
        return "natural_minor"
    if len(key_str) >= 2 and key_str[-1] == "m" and key_str[-2] != "#" and key_str[-2] != "b":
        return "natural_minor"
    return "major"


def _preferred_name(pitch: int, chords: list[Chord]) -> str:
    """Pick the enharmonic spelling most used in the input chords for a pitch class.

    For example, if input has Bbm, Ebm, Db — pitch 10 appears as "Bb" not "A#".
    Falls back to sharp spelling if no input chords use that root.
    """
    pitch = pitch % 12
    counts: Counter[str] = Counter()
    for c in chords:
        if c.root % 12 == pitch:
            counts[c.root_name] += 1
    if counts:
        return counts.most_common(1)[0][0]
    return note_name(pitch)


_MINOR_QUALITIES = {ChordQuality.MINOR, ChordQuality.MINOR7, ChordQuality.MINOR6}
_MAJOR_QUALITIES = {
    ChordQuality.MAJOR, ChordQuality.MAJOR7, ChordQuality.MAJOR6,
    ChordQuality.SUSPENDED2, ChordQuality.SUSPENDED4,
}


def _is_tonic(chord: Chord, pitch: int, mode: str) -> bool:
    qualities = _MINOR_QUALITIES if mode == "natural_minor" else _MAJOR_QUALITIES
    return chord.root % 12 == pitch and chord.quality in qualities


def _auto_detect_key(chords: list[Chord]) -> Key:
    """Score every major and natural-minor key; the best wins.

    Every term is a share of the song (0..1) or a capped count, so a 300-chord
    song weighs the evidence the same way as a 16-chord one. (Counting one
    point per diatonic chord let length swamp the tonic: יום שישי חזר, Am,
    came out E minor because its many Dorian D chords also fit E minor.)

    Uses (pitch_class, mode) internally to avoid Bb/A# vote-splitting.
    """
    if not chords:
        return Key.from_name("C", "major")

    n = len(chords)
    scores: dict[tuple[int, str], float] = {}
    for pitch in range(12):
        for mode in ("major", "natural_minor"):
            try:
                key = Key.from_name(note_name(pitch), mode)
            except ValueError:
                continue
            fit = sum(1 for c in chords if is_diatonic(c, key)) / n
            tonic = sum(1 for c in chords if _is_tonic(c, pitch, mode)) / n
            # V(7) → I resolutions into this tonic
            cadences = sum(
                1 for a, b in pairwise(chords)
                if a.root % 12 == (pitch + 7) % 12
                and a.quality in (ChordQuality.MAJOR, ChordQuality.DOMINANT7)
                and _is_tonic(b, pitch, mode)
            )
            scores[(pitch, mode)] = (
                4 * fit
                + 6 * tonic
                + 1.5 * _is_tonic(chords[0], pitch, mode)
                + 1.5 * _is_tonic(chords[-1], pitch, mode)
                + 2 * min(cadences, 3) / 3
            )

    best_pitch, best_mode = max(scores, key=scores.__getitem__)
    return Key.from_name(_preferred_name(best_pitch, chords), best_mode)
