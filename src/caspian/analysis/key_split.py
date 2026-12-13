"""Split a long unmarked section where the song changes key.

A sheet pasted without blank lines between its verses (a Nagnu copy, where
every word is its own line, never has them) arrives as one long section. Key
changes are found section by section, so a song that moves from A minor to
Bb minor half way through read as one section in A minor, while the same
song opened from search, with its verses apart, showed the key change.

This finds the line where a long section's second part is clearly in another
key and splits the section there, using the same bar as a key change between
two sections (detect_section_key): both parts need a few chords, and the
second part's key must win by a clear margin and fit more of its chords.
"""

from __future__ import annotations

import re

from caspian.analysis.key_detector import _MIN_SECTION_CHORDS, detect_key, detect_section_key
from caspian.models.chord import Chord
from caspian.models.input import SectionInput, SongInput
from caspian.models.key import Key
from caspian.parsing.chord_parser import parse_chord
from caspian.theory.scales import is_diatonic

_AUTO_NAME = re.compile(r"^section_\d+$")


def _parse(symbols: list[str]) -> list[Chord]:
    chords: list[Chord] = []
    for sym in symbols:
        try:
            chords.append(parse_chord(sym))
        except ValueError:
            continue
    return chords


def _same(a: Key, b: Key) -> bool:
    return a.root == b.root and a.mode == b.mode


def _fit(chords: list[Chord], key: Key) -> int:
    return sum(1 for c in chords if is_diatonic(c, key))


def _best_split(section: SectionInput, home: Key) -> int | None:
    """The line where the section's second part starts, if it is in another key."""
    if section.bars or len(section.lines) < 2:
        return None
    per_line = _line_symbols(section)
    if per_line is None:
        return None
    best: tuple[int, int] | None = None
    for cut in range(1, len(per_line)):
        head = _parse([s for line in per_line[:cut] for s in line])
        tail = _parse([s for line in per_line[cut:] for s in line])
        if len(head) < _MIN_SECTION_CHORDS or len(tail) < _MIN_SECTION_CHORDS:
            continue
        head_key = detect_section_key(head, home)
        tail_key = detect_section_key(tail, head_key)
        if _same(head_key, tail_key):
            continue
        score = _fit(head, head_key) + _fit(tail, tail_key)
        if best is None or score > best[0]:
            best = (score, cut)
    return best[1] if best else None


def _line_symbols(section: SectionInput) -> list[list[str]] | None:
    """Each line's chords in playing order (from the section's chord list)."""
    counts = [len(line.chords) for line in section.lines]
    if sum(counts) != len(section.chords):
        return None  # lines and chords disagree: don't guess
    out, i = [], 0
    for n in counts:
        out.append([c.symbol for c in section.chords[i:i + n]])
        i += n
    return out


def _cut(section: SectionInput, cut: int) -> tuple[SectionInput, SectionInput]:
    n = sum(len(line.chords) for line in section.lines[:cut])
    first = section.model_copy(update={"lines": section.lines[:cut], "chords": section.chords[:n]})
    second = section.model_copy(update={"lines": section.lines[cut:], "chords": section.chords[n:]})
    return first, second


def split_at_key_changes(song: SongInput) -> SongInput:
    """The song with each long section split where its key clearly changes.

    Only sections Caspian named itself (section_1, section_2...) are split,
    and they are numbered again in order.
    """
    all_chords = _parse([
        c.symbol for s in song.sections for c in s.chords
    ] + [bc.symbol for s in song.sections for bar in s.bars for bc in bar.content.chords])
    if not all_chords:
        return song
    home = detect_key(all_chords, user_key=song.key or None, user_mode=song.key_mode)

    out: list[SectionInput] = []
    changed = False
    for section in song.sections:
        # A section the sheet named (Verse, פזמון) was marked off by its
        # writer: leave it whole. Only a run Caspian couldn't tell apart is split.
        cut = _best_split(section, home) if _AUTO_NAME.match(section.name) else None
        if cut is None:
            out.append(section)
            continue
        out.extend(_cut(section, cut))
        changed = True
    if not changed:
        return song
    n = 0
    for i, s in enumerate(out):
        if _AUTO_NAME.match(s.name):
            n += 1
            out[i] = s.model_copy(update={"name": f"section_{n}"})
    return song.model_copy(update={"sections": out})


_REPEAT_MARK = re.compile(r"[x×X]\s*\d+|\d+\s*[x×X]")
_NOT_LETTER = re.compile(r"[\W\d_]+")


def _lyric_key(text: str) -> str:
    """A lyric line reduced to its letters, so spacing and punctuation don't matter."""
    return _NOT_LETTER.sub("", _REPEAT_MARK.sub("", text)).lower()


def line_openings(section: SectionInput) -> list[tuple[str, Chord]]:
    """(lyrics, first chord sung) for each of the section's lines that has both."""
    per_line = _line_symbols(section)
    if per_line is None:
        return []
    out: list[tuple[str, Chord]] = []
    for line, symbols in zip(section.lines, per_line):
        words = _lyric_key(line.lyrics)
        chords = _parse(symbols)
        if len(words) >= 6 and chords:
            out.append((words, chords[0]))
    return out


def transposed_repeat_key(
    section: SectionInput, earlier: list[tuple[str, Chord, Key]],
) -> Key | None:
    """The key a section is in if it sings an earlier line again, moved to another key.

    "היי, אני כבר לא תינוק" opens the song on Am and comes back on Bbm: the
    same words on the same kind of chord a half step up, so that part is in
    the song's first key a half step up (Bb minor), whatever its other
    chords lean to. `earlier` holds (lyrics, first chord, key) of lines
    already analysed.
    """
    for words, chord in line_openings(section):
        for old_words, old_chord, old_key in earlier:
            if words != old_words or chord.quality != old_chord.quality:
                continue
            shift = (chord.root - old_chord.root) % 12
            if shift == 0:
                return None  # the same line in the same place: no move
            root = (old_key.root + shift) % 12
            name = next(
                (c.root_name for c in _parse([s.symbol for s in section.chords]) if c.root % 12 == root),
                None,
            )
            from caspian.theory.pitch import note_name
            return Key.from_name(name or note_name(root, prefer_sharp=False), old_key.mode)
    return None
