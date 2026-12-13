"""Pitch class representation and note name utilities.

Uses integer mod 12 pitch classes: C=0, C#=1, D=2, ... B=11.
"""

from __future__ import annotations

NOTE_TO_PITCH: dict[str, int] = {
    "C": 0, "C#": 1, "Db": 1,
    "D": 2, "D#": 3, "Eb": 3,
    "E": 4, "Fb": 4, "E#": 5,
    "F": 5, "F#": 6, "Gb": 6,
    "G": 7, "G#": 8, "Ab": 8,
    "A": 9, "A#": 10, "Bb": 10,
    "B": 11, "Cb": 11, "B#": 0,
}

PITCH_TO_NOTE_SHARP: dict[int, str] = {
    0: "C", 1: "C#", 2: "D", 3: "D#", 4: "E", 5: "F",
    6: "F#", 7: "G", 8: "G#", 9: "A", 10: "A#", 11: "B",
}

PITCH_TO_NOTE_FLAT: dict[int, str] = {
    0: "C", 1: "Db", 2: "D", 3: "Eb", 4: "E", 5: "F",
    6: "Gb", 7: "G", 8: "Ab", 9: "A", 10: "Bb", 11: "B",
}


def parse_note_name(text: str) -> tuple[str, int]:
    """Parse a note name from the start of a string.

    Returns (note_name, pitch_class).
    Raises ValueError if no valid note found.
    """
    # Try two-char match first (e.g. "C#", "Bb")
    if len(text) >= 2 and text[:2] in NOTE_TO_PITCH:
        name = text[:2]
        return name, NOTE_TO_PITCH[name]
    if len(text) >= 1 and text[0] in NOTE_TO_PITCH:
        name = text[0]
        return name, NOTE_TO_PITCH[name]
    raise ValueError(f"No valid note name at start of '{text}'")


def note_name(pitch: int, prefer_sharp: bool = True) -> str:
    """Convert pitch class to note name."""
    pitch = pitch % 12
    if prefer_sharp:
        return PITCH_TO_NOTE_SHARP[pitch]
    return PITCH_TO_NOTE_FLAT[pitch]


def is_flat_key(root_name: str) -> bool:
    """True if a key root implies flat spelling (Bb, Eb, Ab, Db, Gb, F and their minors)."""
    return "b" in root_name or root_name == "F"


def note_name_in_key(pitch: int, scale_pitches: tuple[int, ...], mode: str, key_root_name: str = "") -> str:
    """Convert pitch class to note name using key-appropriate spelling.

    Uses flat spelling for flat keys (Bb, Eb, Ab, Db, Gb, F) and sharp
    spelling for sharp keys. Falls back to the old heuristic when
    key_root_name is not provided.
    """
    pitch = pitch % 12

    # Spell a 7-note scale with one letter per degree (D minor: ... A Bb C),
    # and chromatic notes with the accidental the key signature uses.
    if key_root_name:
        degrees = _spell_scale(key_root_name, scale_pitches)
        if degrees and pitch in scale_pitches:
            return degrees[scale_pitches.index(pitch)]
        prefer_flat = any("b" in d for d in degrees) if degrees else is_flat_key(key_root_name)
        return note_name(pitch, prefer_sharp=not prefer_flat)

    # Legacy fallback: minor keys use flats for upper scale degrees
    if pitch not in scale_pitches:
        return note_name(pitch, prefer_sharp=True)
    idx = scale_pitches.index(pitch)
    if mode in ("natural_minor", "harmonic_minor") and idx >= 5:
        return note_name(pitch, prefer_sharp=False)
    return note_name(pitch, prefer_sharp=True)


_LETTERS = "CDEFGAB"


def _spell_scale(root_name: str, scale_pitches: tuple[int, ...]) -> list[str] | None:
    """Letter-per-degree spelling, or None if the scale isn't 7 notes or needs
    double accidentals (then the caller falls back to plain flats/sharps)."""
    if len(scale_pitches) != 7 or root_name[:1] not in _LETTERS:
        return None
    start = _LETTERS.index(root_name[0])
    names = []
    for i, p in enumerate(scale_pitches):
        letter = _LETTERS[(start + i) % 7]
        accidental = {0: "", 1: "#", 11: "b"}.get((p - NOTE_TO_PITCH[letter]) % 12)
        if accidental is None:
            return None
        names.append(letter + accidental)
    return names


_LETTERS = "CDEFGAB"
_NATURAL = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
# Letter steps above a chord root for each interval: b2 2 b3 3 4 b5 5 b6 6 b7 7.
_LETTER_STEP = {0: 0, 1: 1, 2: 1, 3: 2, 4: 2, 5: 3, 6: 4, 7: 4, 8: 5, 9: 5, 10: 6, 11: 6}


def note_name_in_chord(pitch: int, root_name: str, bass_name: str = "", augmented: bool = False) -> str:
    """Spell a chord's note from its root, the way the chord symbol spells it.

    C7's seventh is Bb, not A#; Am/G#'s bass is G#, as written. A line moving
    through chords (C - Cmaj7 - C7: C-B-Bb) is then spelled the way each chord
    on the sheet spells it. A note the root can't spell with one sharp or flat
    falls back to plain sharp/flat spelling by the root's own accidental.
    """
    pitch %= 12
    if bass_name and NOTE_TO_PITCH.get(bass_name) == pitch:
        return bass_name
    try:
        root_letter, root = root_name[0], NOTE_TO_PITCH[root_name]
    except (IndexError, KeyError):
        return note_name(pitch)
    interval = (pitch - root) % 12
    step = 4 if (augmented and interval == 8) else _LETTER_STEP[interval]
    letter = _LETTERS[(_LETTERS.index(root_letter) + step) % 7]
    diff = (pitch - _NATURAL[letter]) % 12
    if diff == 0:
        return letter
    if diff == 1:
        return letter + "#"
    if diff == 11:
        return letter + "b"
    return note_name(pitch, prefer_sharp="b" not in root_name)
