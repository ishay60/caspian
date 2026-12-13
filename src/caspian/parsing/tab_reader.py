"""Read guitar (and bass) tab staves as notes.

A tab staff has one line per string, the top line the highest string (the
1st, high e) and the bottom line the lowest (the 6th, low E). A number on a
line is the fret to press on that string; numbers stacked in one column are
played together. Letters between numbers say how to get from one note to the
next: h hammer-on, p pull-off, b bend, / slide up, \\ slide down
(https://www.fender.com/articles/techniques/how-to-read-tabs); x is a muted
note (https://www.musicradar.com/news/how-to-read-guitar-tab).

Tabs say little about rhythm: spacing only hints at timing
(https://www.fender.com/articles/techniques/how-to-read-tabs). So this reader
gives the notes and their order, grouped into bars where the tab draws bar
lines, and no durations.

A staff that doesn't line up (strings of different lengths beyond a few
characters, or fewer than four lines) is not read: Caspian keeps the chords
and says nothing about notes rather than guess.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from caspian.theory.pitch import NOTE_TO_PITCH

# Standard tunings, low string to high, as MIDI numbers.
# Guitar E2 A2 D3 G3 B3 E4 (https://en.wikipedia.org/wiki/Guitar_tunings);
# bass E1 A1 D2 G2, an octave under the guitar's four lowest strings
# (https://en.wikipedia.org/wiki/Bass_guitar_tuning); seven-string
# B1 E2 A2 D3 G3 B3 E4 (https://guitartuner.io/tuning/7-string-standard).
STANDARD_GUITAR = (40, 45, 50, 55, 59, 64)
STANDARD_BASS = (28, 33, 38, 43)
STANDARD_7_STRING = (35, 40, 45, 50, 55, 59, 64)  # a low B added

# "e|", "B||", "D#|", "Eb |", or a bare "|" (unlabelled staff), then the string.
_STAFF_LINE = re.compile(
    r"^\s*(?P<label>[A-Ga-g](?:#|b)?)?\s?(?P<bars>\|{1,2})(?P<body>[-0-9hpbrsxX/\\~|*().<>^=:\s]*?)\s*$"
)
_TECHNIQUES = {"h": "hammer-on", "p": "pull-off", "b": "bend", "r": "release",
               "/": "slide up", "\\": "slide down", "s": "slide", "~": "vibrato"}

# A staff whose strings differ in length by more than this is not lined up.
_MAX_RAGGED = 3


@dataclass
class TabNote:
    string: int          # 1 = highest string (the top line), as tab books number them
    fret: int
    midi: int            # MIDI note number (60 = middle C)
    technique: str | None = None   # how this note is reached from the one before on its string


@dataclass
class TabEvent:
    """Notes struck together: one column of the staff."""
    column: int
    bar: int             # 0-based bar within the staff
    # Where the column falls in its bar, 0 (the bar's start) to 1 (its end).
    # Text tabs carry no rhythm, but their spacing roughly shows which notes
    # are long and which are short (https://www.oocities.org/yesmusic/whatistab.htm).
    position: float = 0.0
    notes: list[TabNote] = field(default_factory=list)
    muted_strings: list[int] = field(default_factory=list)


@dataclass
class TabStaff:
    labels: list[str]            # string names, top line first ("e", "B", ...)
    tuning: tuple[int, ...]      # MIDI of each open string, top line first
    events: list[TabEvent] = field(default_factory=list)
    bars: int = 1
    repeat: int = 1              # "x2" at the end of the staff: play it twice
    first_line: int = 0          # index of the staff's first line in the text
    last_line: int = 0
    lines: list[str] = field(default_factory=list)   # the staff as written, top line first


def is_staff_line(line: str) -> bool:
    """One line of a tab staff: a string label or bar, then dashes and frets."""
    m = _STAFF_LINE.match(line)
    return bool(m) and m.group("body").count("-") >= 4


def _tuning_from_labels(labels: list[str]) -> tuple[int, ...] | None:
    """Open-string pitches from the labels, top line first.

    Each string, going up from the bottom, is the nearest pitch above the one
    under it with the labelled note name. The lowest string is placed near
    the standard low string for its count of strings (E2 for six, E1 for
    four), so a drop-D "D" lands on D2.
    """
    try:
        classes = [NOTE_TO_PITCH[l[0].upper() + l[1:]] for l in labels]
    except KeyError:
        return None
    low_ref = {4: STANDARD_BASS[0], 5: STANDARD_BASS[0], 7: STANDARD_7_STRING[0]}.get(len(labels), STANDARD_GUITAR[0])
    bottom = classes[-1]
    # The pitch with that name closest to the reference low string.
    low = min((low_ref - 6 + k for k in range(12)), key=lambda p: (p % 12 != bottom, abs(p - low_ref)))
    pitches = [low]
    for pc in reversed(classes[:-1]):
        nxt = pitches[-1] + 1
        while nxt % 12 != pc:
            nxt += 1
        pitches.append(nxt)
    return tuple(reversed(pitches))


def _default_tuning(n: int) -> tuple[int, ...] | None:
    by_count = {6: STANDARD_GUITAR, 4: STANDARD_BASS, 7: STANDARD_7_STRING}
    t = by_count.get(n)
    return tuple(reversed(t)) if t else None


def read_staff(lines: list[str], first_line: int = 0) -> TabStaff | None:
    """Read one staff (its lines, top string first). None if it doesn't line up."""
    if not 4 <= len(lines) <= 7:
        return None
    matches = [_STAFF_LINE.match(l) for l in lines]
    if not all(matches):
        return None
    labels = [m.group("label") or "" for m in matches]
    if all(labels):
        tuning = _tuning_from_labels(labels)
    elif not any(labels):
        tuning = _default_tuning(len(lines))
        labels = []
    else:
        return None
    if tuning is None:
        return None

    bodies = [m.group("body").rstrip() for m in matches]
    lengths = [len(b) for b in bodies]
    if max(lengths) - min(lengths) > _MAX_RAGGED:
        return None
    width = max(lengths)
    bodies = [b.ljust(width, "-") for b in bodies]

    repeat = 1
    for b in bodies:
        # "|x2||" at the end of a string: a repeat mark, not a muted note.
        rep = re.search(r"\|x(\d+)\|*$", b)
        if rep:
            repeat = max(repeat, int(rep.group(1)))

    # Fret numbers: (string index, start column, end column, fret).
    tokens: list[tuple[int, int, int, int]] = []
    muted: list[tuple[int, int]] = []
    technique_at: dict[tuple[int, int], str] = {}
    for s, body in enumerate(bodies):
        for m in re.finditer(r"\d+", body):
            start = m.start()
            # "x2" repeat marks are not frets.
            if start >= 2 and body[start - 2:start] in ("|x", "|X"):
                continue
            fret = int(m.group())
            if fret > 24 and len(m.group()) > 2:
                return None
            tokens.append((s, start, m.end() - 1, fret))
            if start > 0 and body[start - 1] in _TECHNIQUES:
                technique_at[(s, start)] = _TECHNIQUES[body[start - 1]]
        for m in re.finditer(r"[xX](?!\d)", body):
            muted.append((s, m.start()))

    # Bar lines: a column where every string has "|".
    bar_columns = [c for c in range(width) if all(b[c] == "|" for b in bodies)]

    def bar_of(col: int) -> int:
        return sum(1 for c in bar_columns if c < col and c > 0)

    def position_in_bar(col: int) -> float:
        # Tabs pad each bar with a dash after the bar line ("|-7---"): the
        # first note after it falls on the bar's first beat.
        start = max([c + 1 for c in bar_columns if c < col], default=0) + 1
        end = min([c for c in bar_columns if c > col], default=width)
        return round(min(max(col - start, 0) / max(end - start, 1), 1.0), 4)

    tokens.sort(key=lambda t: (t[1], t[0]))
    events: list[TabEvent] = []
    group_end = -1
    for s, start, end, fret in tokens:
        if not events or start > group_end:
            events.append(TabEvent(column=start, bar=bar_of(start), position=position_in_bar(start)))
            group_end = end
        else:
            group_end = max(group_end, end)
        events[-1].notes.append(TabNote(
            string=s + 1, fret=fret, midi=tuning[s] + fret,
            technique=technique_at.get((s, start)),
        ))
    for s, col in muted:
        for ev in events:
            if ev.column <= col <= ev.column + 1:
                ev.muted_strings.append(s + 1)
    # Number bars by the ones that hold notes: the "|--||" after a repeat
    # mark is the end of the staff, not a bar of music.
    used = sorted({ev.bar for ev in events})
    renumber = {b: i for i, b in enumerate(used)}
    for ev in events:
        ev.bar = renumber[ev.bar]
    bars = max(1, len(used))
    return TabStaff(
        labels=labels, tuning=tuning, events=events, bars=bars, repeat=repeat,
        first_line=first_line, last_line=first_line + len(lines) - 1,
        lines=[l.rstrip() for l in lines],
    )


def find_staves(text: str) -> list[TabStaff]:
    """Every readable staff in a pasted text, in order."""
    lines = text.replace(" ", " ").splitlines()
    staves: list[TabStaff] = []
    i = 0
    while i < len(lines):
        if not is_staff_line(lines[i]):
            i += 1
            continue
        j = i
        while j < len(lines) and is_staff_line(lines[j]):
            j += 1
        block = lines[i:j]
        # Two staves with no blank line between them: split every 6 lines
        # when the labels start over.
        staff = read_staff(block, first_line=i)
        if staff is None and len(block) % 6 == 0 and len(block) > 6:
            for k in range(0, len(block), 6):
                part = read_staff(block[k:k + 6], first_line=i + k)
                if part:
                    staves.append(part)
        elif staff is not None:
            staves.append(staff)
        i = j
    return staves


_NAMES_SHARP = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def midi_name(midi: int) -> str:
    """MIDI number to a name with octave: 60 = C4, 64 = E4."""
    return f"{_NAMES_SHARP[midi % 12]}{midi // 12 - 1}"
