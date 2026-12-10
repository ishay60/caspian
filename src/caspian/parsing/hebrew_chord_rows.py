"""Hebrew chord sheets copied as plain text with chord rows over lyric rows.

This is what a copy from Tab4u gives (checked on a live Tab4u song page,
2026-12-10): each chord row sits on its own line above the Hebrew words,
padded with spaces so each chord stands over its word; a blank line ends
each block; section labels are lines like "פזמון:" or "סיום:"; and a later
chorus is often only named ("פזמון x2", "מעבר כמו הפתיחה") instead of
written out again. Tab4u does not label most verses: a new block of lyrics
after another one is a new part of the song.

The text is grouped into the same blocks a fetched Tab4u page gives and goes
through the same converter, so a pasted sheet reads like the fetched one.
"""

from __future__ import annotations

import re

from caspian.models.input import SongInput
from caspian.parsing.rtl_handler import has_hebrew
from caspian.parsing.section_detector import detect_section

_BIDI_MARKS = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]")
_CREDIT = re.compile(r"^(?:מילים|לחן|מילים ולחן|מחבר|מלחין|ביצוע)\s*:\s*(.+)$")
# "פזמון x2", "פזמון ×2", "פזמון פעמיים", "מעבר כמו הפתיחה", "כמו הפזמון"
_LIKE = re.compile(r"כמו\s+ה?(\S+)")
_REPEAT_ONLY = re.compile(r"^(?:[x×X]\s*\d+|\d+\s*[x×X])$")
_TIMES = re.compile(r"(?:[x×X]\s*\d+|\d+\s*[x×X]|פעמיים)\s*$")


def _is_chord_row(line: str) -> bool:
    from caspian.sources.converter import _is_chord_line

    return _is_chord_line(line) and not has_hebrew(line)


def _is_header(line: str) -> bool:
    s = line.strip()
    if _is_chord_row(s):
        return False
    if detect_section(s) is not None:
        return True
    # A short line ending in ":" ("מעבר לבית:"): Tab4u has no header markup
    if s.endswith(":") and len(s.split()) <= 3:
        return True
    # A part that is only named: "פזמון x2", "מעבר כמו הפתיחה"
    words = _TIMES.sub("", s).strip()
    return bool(_LIKE.search(s) or (words != s and detect_section(words) is not None)) and len(s.split()) <= 4


def looks_like_hebrew_chord_rows(text: str) -> bool:
    """True for Hebrew lyric rows under chord rows (at least two such pairs)."""
    if not has_hebrew(text) or "[" in text:
        return False
    lines = [_BIDI_MARKS.sub("", ln).strip() for ln in text.split("\n")]
    if any("|" in ln and has_hebrew(ln) for ln in lines):
        return False  # "chords | lyrics": Format A
    pairs = 0
    for a, b in zip(lines, lines[1:]):
        if a and _is_chord_row(a) and has_hebrew(b) and not _is_header(b):
            # one chord over one word is the word-per-line copy (Nagnu, Negina)
            if len(a.split()) > 1 or len(b.split()) > 2:
                pairs += 1
    return pairs >= 2


def _is_reference(name: str) -> bool:
    """A part that is only named, not written out: "פזמון x2", "מעבר כמו הפתיחה"."""
    return bool(_LIKE.search(name) or _TIMES.search(name))


def _fill_references(sections: list) -> None:
    """Write out each part that is only named with the lines of the part it names."""
    from caspian.parsing.rtl_handler import detect_section_type

    for k, sec in enumerate(sections):
        if not _is_reference(sec.name) or any(ln.strip() for ln in sec.lines):
            continue
        like = _LIKE.search(sec.name)
        target = like.group(1) if like else _TIMES.sub("", sec.name).strip()
        kind = detect_section_type(target)
        for earlier in reversed(sections[:k]):
            if _is_reference(earlier.name) or not any(ln.strip() for ln in earlier.lines):
                continue
            if earlier.name == target or (
                kind not in ("", "verse", "vocal", "default") and detect_section_type(earlier.name) == kind
            ):
                sec.lines = list(earlier.lines)
                break


def parse_hebrew_chord_rows(text: str) -> SongInput:
    """Parse a Tab4u-style plain-text paste the way a fetched Tab4u page is parsed."""
    from caspian.sources.base import RawChordSheet
    from caspian.sources.converter import convert_raw_to_song_input
    from caspian.sources.tab4u import _parse_blocks

    lines = [_BIDI_MARKS.sub("", ln).replace("\t", "    ").rstrip() for ln in text.split("\n")]

    # Free text above the first chord row or label: title, then artist
    title = artist = ""
    start = 0
    for start, line in enumerate(lines):
        s = line.strip()
        if not s:
            continue
        if _is_chord_row(s) or _is_header(s):
            break
        credit = _CREDIT.match(s)
        if credit:
            artist = artist or credit.group(1).strip()
        elif not title:
            title = s
        elif not artist:
            artist = s
    else:
        start = len(lines)

    blocks: list[list[tuple[str, str]]] = [[]]
    for line in lines[start:]:
        s = line.strip()
        if not s:
            blocks.append([])
        elif _is_header(s):
            name = s.rstrip(":").strip()
            if _is_reference(name):
                # A block of its own, held open by an empty row, so the lyrics
                # after it start a part of their own; written out below
                blocks.append([("header", name), ("lyrics", "")])
                blocks.append([])
            else:
                blocks[-1].append(("header", name))
        elif _REPEAT_ONLY.match(s) and blocks[-1] and blocks[-1][-1][0] == "lyrics":
            # "x4" under a line: that line is sung four times
            kind, prev = blocks[-1][-1]
            blocks[-1][-1] = (kind, f"{prev} {s}")
        elif _is_chord_row(s):
            blocks[-1].append(("chords", line))
        else:
            blocks[-1].append(("lyrics", line))
    sections = _parse_blocks([b for b in blocks if b])
    _fill_references(sections)

    raw = RawChordSheet(
        title=title,
        artist=artist,
        key=None,
        sections=[s for s in sections if any(ln.strip() for ln in s.lines)],
        # Tab4u's own chord spellings ("Bsus7") are read as on a fetched page
        source_url="paste:tab4u",
    )
    song = convert_raw_to_song_input(raw)
    return song.model_copy(update={"key": "", "key_mode": ""})
