"""Clean up text pasted from chord websites before its format is detected.

Each site's copy brings its own noise. What is removed or rewritten here was
seen on the live sites (see docs/paste-formats.md for each one):

- Ultimate Guitar: Windows line ends (CRLF) and spacer lines of one space.
- Tab4u: every space is a no-break space (U+00A0), the "play tab" button's
  text ("נגן טאב") is glued to the section label ("פתיחה:נגן טאב"), and guitar
  tab staves ("e|--7--|") sit between the chord rows.
- Cifra Club: each line starts with a zero-width space (U+200B).
- Chordify: chords are written with music symbols: "E♭", "F♯", "Gₘ" (minor as a
  subscript m), "B♭⁷" (superscript digits), and "𝄽" for a rest.
- Negina: "*" marks a held syllable ("רים****"), "*" alone marks a gap, and "→"
  shows which way the intro chords run.

The result keeps every line break, so the format readers see the same rows.
"""

from __future__ import annotations

import re

_LINE_ENDS = re.compile(r"\r\n?")
# No-break and other fixed-width spaces
_SPACES = re.compile("[\u00a0\u2007\u202f\u2009\u200a]")
# Zero-width characters with no meaning in a chord sheet (direction marks are
# left to the readers, which strip them where they break chord symbols)
_ZERO_WIDTH = re.compile("[\u200b\u200c\u200d\u2060\ufeff]")

_SUPERSCRIPT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺", "0123456789+")
_MUSIC_SYMBOLS = str.maketrans({"♭": "b", "♯": "#", "♮": "", "ₘ": "m", "ᵐ": "m"})
# Rests and other music glyphs that aren't chords: "𝄽", "𝄾", "𝄼"
_RESTS = re.compile("[\U0001D13A-\U0001D143]")

# One line of a guitar tab staff: "e|---0--|", "B||-7-7--|", "G|--9-|x2||"
_TAB_STAFF = re.compile(r"^\s*[eBGDAEbgda]\s?\|{1,2}[-0-9hpbrsx/\\~|*().<>^=:\s]*$")
_TAB_UI = re.compile(r"\s*נגן טאב\s*$")

_CHORD = r"[A-G][#b]?(?:[a-zA-Z0-9+#/ø°]|\([^()\s]*\))*"
# Cifra Club writes an instrumental run in brackets: "( F  Dm  Bb  C )"
_BRACKETED_CHORDS = re.compile(rf"^(\s*)\(\s*((?:{_CHORD}\s+)*{_CHORD})\s*\)\s*$")
_ONE_CHORD = re.compile(rf"^\s*{_CHORD}\s*$")
# Chordify lists a chord per line: four to a row reads like its grid
_CHORDS_PER_ROW = 4

_HEBREW = r"[א-ת]"
_HOLD_MARKS = re.compile(rf"(?<={_HEBREW})\*+|\*+(?={_HEBREW})")
_MARK_ONLY = re.compile(r"^\s*(?:\*+|[→←⟶⟵]+)\s*$")


def _is_tab_staff(line: str) -> bool:
    return bool(_TAB_STAFF.match(line)) and line.count("-") >= 4


def clean_paste(text: str) -> str:
    """Remove the copy noise of chord sites, keeping every line break."""
    text = _LINE_ENDS.sub("\n", text)
    text = _SPACES.sub(" ", text)
    text = _ZERO_WIDTH.sub("", text)
    text = text.translate(_SUPERSCRIPT).translate(_MUSIC_SYMBOLS)
    text = _RESTS.sub("", text)

    out: list[str] = []
    for line in text.split("\n"):
        if _is_tab_staff(line):
            continue  # tab staves: notes, not chords
        if "נגן טאב" in line:  # a search from every space of a long blank line was n^2 (audit 15 Dec 2026)
            line = _TAB_UI.sub("", line)
        if _MARK_ONLY.match(line):
            # Negina's "*" gap line comes before each part's label: keep the gap
            out.append("")
            continue
        line = _HOLD_MARKS.sub("", line)
        line = _BRACKETED_CHORDS.sub(r"\1\2", line)
        out.append(line)

    # The staves leave runs of blank lines behind: keep at most one
    cleaned: list[str] = []
    for line in out:
        if not line.strip() and cleaned and not cleaned[-1].strip():
            continue
        cleaned.append(line)
    cleaned = _chord_list_rows(cleaned)
    return "\n".join(cleaned).strip("\n")


def _chord_list_rows(lines: list[str]) -> list[str]:
    """A list of chords alone, one a line (Chordify), as rows of four."""
    chords = [ln.strip() for ln in lines if ln.strip()]
    if len(chords) < 8 or not all(_ONE_CHORD.match(c) for c in chords):
        return lines
    return [" ".join(chords[k:k + _CHORDS_PER_ROW]) for k in range(0, len(chords), _CHORDS_PER_ROW)]
