"""Plain-text chord sheets with chords over Latin-script lyrics.

This is what you get when you copy a song off Ultimate Guitar (or most
English chord sites) as text: an optional chord-fingering legend
("Eaug      x7655x"), "[Verse 1]" headers, and chord rows over lyric lines.

Format A's own reader expects Hebrew under a chord row or "chords | lyrics",
so it read English lyric lines as chords ("But", "And", "For") and the
legend as a section. Here the text is split into the same sections and rows
a fetched UG page gives, and goes through the same converter, so a pasted
sheet reads like the fetched one.
"""

from __future__ import annotations

import re

from caspian.models.input import SongInput
from caspian.parsing.rtl_handler import has_hebrew

_HEADER_RE = re.compile(r"^\[([^\[\]]+)\]\s*$")
_METADATA_RE = re.compile(r"^(title|artist|key)\s*:\s*(.+)$", re.IGNORECASE)
# Chord-fingering legend: "F         133211", "Eb        665x4x", "F#m*   x9(11)(11)(10)9"
_LEGEND_RE = re.compile(r"\s*[A-G]\S*\s+(?:[xX0-9]|\(\d{1,2}\)){6}\s*")
_BIDI_MARKS = re.compile("[​-‏‪-‮⁠-⁩﻿]")


def _is_chord_row(line: str) -> bool:
    from caspian.sources.converter import _is_chord_line

    return _is_chord_line(line)


def _is_words(line: str) -> bool:
    s = line.strip()
    return bool(s) and not _is_chord_row(s) and not _HEADER_RE.match(s) \
        and not _LEGEND_RE.fullmatch(s) and any(c.isalpha() for c in s)


def looks_like_chords_over_lyrics(text: str) -> bool:
    """True for a Latin-script sheet of chord rows over lyric lines.

    Hebrew sheets and "chords | lyrics" or bar-line sheets keep their own
    readers; this needs at least two chord rows with a lyric line under them.
    """
    if has_hebrew(text) or "|" in text or "{" in text:
        return False
    lines = [ln.replace(" ", " ").rstrip() for ln in _BIDI_MARKS.sub("", text).split("\n")]
    pairs = sum(
        1 for a, b in zip(lines, lines[1:])
        if a.strip() and _is_chord_row(a) and not _LEGEND_RE.fullmatch(a) and _is_words(b)
        and not _METADATA_RE.match(b.strip())
    )
    return pairs >= 2


def parse_chords_over_lyrics(text: str) -> SongInput:
    """Parse a chords-over-lyrics paste the way a fetched UG sheet is parsed."""
    from caspian.sources.base import RawChordSheet, RawSection
    from caspian.sources.converter import convert_raw_to_song_input

    text = _BIDI_MARKS.sub("", text).replace(" ", " ").replace("\t", "    ")
    meta: dict[str, str] = {}
    sections: list[RawSection] = []
    current: RawSection | None = None
    for line in text.split("\n"):
        line = line.rstrip()
        s = line.strip()
        header = _HEADER_RE.match(s)
        if header:
            current = RawSection(name=header.group(1).strip())
            sections.append(current)
            continue
        if not s or _LEGEND_RE.fullmatch(s):
            continue  # blank, or a fingering ("Eaug  x7655x"): not part of the song
        m = _METADATA_RE.match(s)
        if m and current is None:
            meta[m.group(1).lower()] = m.group(2).strip()
            continue
        if current is None:
            if not _is_chord_row(s):
                continue  # free text above the song (title, notes)
            current = RawSection(name="Verse")
            sections.append(current)
        current.lines.append(line)

    raw = RawChordSheet(
        title=meta.get("title", ""),
        artist=meta.get("artist", ""),
        key=meta.get("key"),
        sections=[s for s in sections if s.lines],
        source_url="paste",
    )
    song = convert_raw_to_song_input(raw)
    if not meta.get("key"):
        song = song.model_copy(update={"key": "", "key_mode": ""})
    return song
