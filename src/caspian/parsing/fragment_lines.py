"""English chord sheets copied as plain text from sites that box each chord.

Songsterr and Chordie draw a lyric line as a row of boxes, each a chord with
the words that follow it. Copied as plain text (checked on both sites,
2026-12-10), every box becomes its own lines: the chord on one line, then
the words under it, and a blank line ends the lyric line:

    I                 <- words before the first chord
    E                 <- chord
    once was lost but <- words under it, with their spaces
    A
    now am
    ...
    <blank>           <- end of the lyric line

The spaces at the ends of the pieces still say where words end ("Grace ap" +
"pear" is one word, "appear"), so the line is rebuilt exactly, as inline
chords ("I [E]once was lost but [A]now am"), for the ChordPro reader.

One letter is ambiguous: a line can start with the word "A" right before a
chord ("A" + "[E]mazing"), and "A" is also a chord. It is read as a word
when another chord follows it at once and the piece after that goes on a
word with a small letter.
"""

from __future__ import annotations

import re

from caspian.parsing.rtl_handler import has_hebrew
from caspian.parsing.section_detector import detect_section

_CHORD = re.compile(r"[A-G][#b]?(?:[a-zA-Z0-9+#/ø°]|\([^()\s]*\))*")


def _is_chords(line: str) -> bool:
    tokens = line.split()
    return bool(tokens) and all(_CHORD.fullmatch(t) for t in tokens)


def looks_like_fragment_lines(text: str) -> bool:
    """True for Latin-script lyrics broken into a line per chord box."""
    if has_hebrew(text) or "[" in text or "|" in text:
        return False
    lines = [ln for ln in text.split("\n") if ln.strip()]
    chord_lines = [ln for ln in lines if _is_chords(ln)]
    words = [ln for ln in lines if not _is_chords(ln)]
    if len(chord_lines) < 6 or len(words) < 6:
        return False
    lone = sum(1 for ln in chord_lines if len(ln.split()) == 1)
    short = sum(1 for ln in words if len(ln.split()) <= 6)
    # a chord alone on its line, right before words, again and again
    before_words = sum(
        1 for a, b in zip(lines, lines[1:]) if _is_chords(a) and len(a.split()) == 1 and not _is_chords(b)
    )
    # and lyric lines that come in more than one piece (a chord-over-lyrics
    # sheet has one lyric line under each chord row)
    groups, pieces = 0, 0
    for ln in text.split("\n") + [""]:
        if not ln.strip():
            groups += pieces >= 2
            pieces = 0
        elif not _is_chords(ln):
            pieces += 1
    return (lone >= 0.9 * len(chord_lines) and short >= 0.8 * len(words)
            and before_words >= 6 and groups >= 3)


def fragments_to_inline(text: str) -> str:
    """Rebuild a chord-box paste as inline-chord lines ("I [E]once was lost")."""
    lines = text.split("\n")
    out: list[str] = []
    parts: list[str] = []
    pending: list[str] = []

    def end_line() -> None:
        if pending:
            parts.append(" " + " ".join(f"[{c}]" for c in pending))
            pending.clear()
        line = re.sub(r"\s+", " ", "".join(parts)).strip()
        if line:
            out.append(line)
        parts.clear()

    k = 0
    while k < len(lines):
        raw = lines[k]
        s = raw.strip()
        if not s:
            end_line()
        elif _is_chords(s):
            nxt = lines[k + 1].strip() if k + 1 < len(lines) else ""
            after = lines[k + 2] if k + 2 < len(lines) else ""
            if (s == "A" and not pending and _is_chords(nxt) and len(nxt.split()) == 1
                    and after[:1].islower()):
                parts.append("A")  # the word "A" with a chord inside the next word
            else:
                pending.extend(s.split())
        elif detect_section(s) is not None and not parts and not pending:
            end_line()
            out.append(s)
        else:
            chords = "".join(f"[{c}]" for c in pending)
            pending.clear()
            if chords:
                lead = raw[: len(raw) - len(raw.lstrip())]
                parts.append(lead + chords + raw.lstrip())
            else:
                parts.append(raw)
        k += 1
    end_line()
    return "\n".join(out)
