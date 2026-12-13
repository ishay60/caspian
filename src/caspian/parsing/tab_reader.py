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
# A labelled string may also start straight with dashes ("e-----5---|", "D#--9--")
# or after a colon ("e:----8--"). Some tabs leave out names and the opening bar
# altogether ("-15----15---|---18--", UG's Free Bird solo tab 73841): such a line
# counts when it has a bar line or a fret, so a "-------" rule under a heading doesn't.
_STAFF_LINE = re.compile(
    r"^\s*(?:(?P<label>[A-Ga-g](?:#|b)?)?\s?(?P<bars>\|{1,2}|:(?=-))|(?P<label2>[A-Ga-g](?:#|b)?)(?=--)"
    r"|(?P<bare>)(?=-))(?P<body>.*?)\s*$"
)
# What a string is drawn with. Tabs on the web add much more (repeat dots "o|",
# "t" for tapping, "PM", "(5)", notes to the player), so a line counts as a
# string when most of it is this, not only when all of it is.
_STRING_CHARS = set("-|0123456789~=")   # "~" vibrato and "=" held notes run along the string
_MIN_STRING_SHARE = 0.6
_REPEAT_TAIL = re.compile(r"\s*[xX]\s?(\d+)\s*")


def _string_body(body: str, min_dashes: int) -> str | None:
    """The string itself, without a note written after its last bar line.

    "--5--|  <- play twice" keeps "--5--|"; a "x2" after the last bar stays
    as "|x2", the form the reader takes as a repeat mark. None if the text is
    not a tab string.
    """
    last = body.rfind("|")
    if last >= 0:
        tail = body[last + 1:]
        rep = _REPEAT_TAIL.fullmatch(tail)
        if rep:
            body = body[:last + 1] + "x" + rep.group(1)
        elif tail.strip() and "--" not in tail:
            body = body[:last + 1]
    if body.count(" ") > len(body) * 0.2:
        return None   # a line of marks over the staff ("|   PM----|"), not a string
    core = body.replace(" ", "")
    if core.count("-") < min_dashes:
        return None
    if sum(c in _STRING_CHARS for c in core) < len(core) * _MIN_STRING_SHARE:
        return None
    return body.rstrip()


def _string_line(line: str, min_dashes: int = 4) -> tuple[str, str] | None:
    """(label, string) for one line of a staff, or None."""
    m = _STAFF_LINE.match(line)
    if not m:
        return None
    if m.group("bare") is not None and not re.search(r"[|\d]", m.group("body")):
        return None
    body = _string_body(m.group("body"), min_dashes)
    return None if body is None else (m.group("label") or m.group("label2") or "", body)


_TECHNIQUES = {"h": "hammer-on", "p": "pull-off", "b": "bend", "r": "release",
               "/": "slide up", "\\": "slide down", "s": "slide", "~": "vibrato"}

# String names of a standard staff, top line first, by number of strings.
_STANDARD_LABELS = {6: ("e", "B", "G", "D", "A", "E"), 4: ("G", "D", "A", "E"), 7: ("e", "B", "G", "D", "A", "E", "B")}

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
    return _string_line(line) is not None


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


def tuning_from_names(low_to_high: list[str]) -> tuple[int, ...] | None:
    """Open-string pitches, top line first, from a tuning written low to high
    ("D A D G B E", "Eb Ab Db Gb Bb Eb")."""
    return _tuning_from_labels(list(reversed(low_to_high)))


def read_staff(lines: list[str], first_line: int = 0,
               tuning: tuple[int, ...] | None = None) -> TabStaff | None:
    """Read one staff (its lines, top string first). None if it doesn't line up."""
    if not 4 <= len(lines) <= 7:
        return None
    strings = [_string_line(l, min_dashes=1) for l in lines]
    if not all(strings):
        return None
    labels = [label for label, _ in strings]
    if all(labels):
        tuning = _tuning_from_labels(labels)
    elif not any(labels):
        # No string names: the tuning the page states, else standard.
        if tuning is None or len(tuning) != len(lines):
            tuning = _default_tuning(len(lines))
        labels = []
    else:
        # Some strings unlabelled ("e| ... |  ... G| D| ..."): the missing ones
        # take their standard name for a staff of this many strings.
        names = _STANDARD_LABELS.get(len(lines))
        if names is None:
            return None
        tuning = _tuning_from_labels([l or n for l, n in zip(labels, names)])
        labels = []
    if tuning is None:
        return None

    bodies = [body for _, body in strings]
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
            digits = m.group()
            if len(digits) > 2:
                # Frets written with nothing between them ("1517" = 15, 17).
                # An odd run can't be told apart ("121"): those notes are left out.
                if len(digits) % 2:
                    continue
                pairs = [(start + k, int(digits[k:k + 2])) for k in range(0, len(digits), 2)]
                if any(f > 24 for _, f in pairs):
                    continue
                tokens.extend((s, at, at + 1, f) for at, f in pairs)
            else:
                tokens.append((s, start, m.end() - 1, int(digits)))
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


def find_staves(text: str, tuning: tuple[int, ...] | None = None) -> list[TabStaff]:
    """Every readable staff in a pasted text, in order. `tuning` (top line
    first) is used for staves that don't name their strings."""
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
        staff = read_staff(block, first_line=i, tuning=tuning)
        if staff is None and len(block) % 6 == 0 and len(block) > 6:
            for k in range(0, len(block), 6):
                part = read_staff(block[k:k + 6], first_line=i + k, tuning=tuning)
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
