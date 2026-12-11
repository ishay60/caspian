"""Chord sheets copied as plain text from sites that put each word in its own box.

Nagnu (nagnu.co.il) draws every word, and every piece of a word a chord
lands inside, as its own box with the chord above it. Copied as plain text,
each box becomes a line, so a sheet arrives as one chord or one word (or
part of a word) per line:

    Am          <- chord
    היי,        <- word
    אני
    כ           <- first part of "כבר"
    G           <- chord in the middle of the word
    בר          <- rest of it

The plain text no longer says where lyric lines end or which pieces belong
to one word, so this rebuilds them by rule: Hebrew letters that only ever
start or end a word (final forms, one-letter prefixes) tell when a chord
split a word, and a new line starts at a chord once a line is long enough,
or after chords with no words under them. The result is written as inline
chords ("[Am]היי, אני כ[G]בר"), which the ChordPro reader turns into chords
over the right words. Pasting straight into Caspian from the site keeps the
exact lines and words (the frontend reads the copied HTML instead).
"""

from __future__ import annotations

import re

from caspian.parsing.rtl_handler import has_hebrew
from caspian.parsing.section_detector import detect_section

_BIDI_MARKS = re.compile("[​-‏‪-‮⁠-⁩﻿]")
_CHORD = re.compile(r"[A-G][#b]?(?:[a-zA-Z0-9+#/ø°]|\([^()\s]*\))*")
_REPEAT = re.compile(r"^(?:[x×X]\s*\d+|\d+\s*[x×X])$")
_HEBREW_LETTERS = re.compile(r"[א-ת]")

# Letters with a separate final form: written this way, they can't end a word
_NON_FINAL = set("כמנפצ")
# Final forms: they can't start a word
_FINAL = set("ךםןףץ")
# Prefixes that never stand alone ("כש" + "אהיה" = "כשאהיה")
_PREFIXES = {"כש", "וכש", "שכש", "מש", "וש"}
# Section names a lyric word is unlikely to be on its own
_CLEAR_LABELS = {"פזמון", "פתיחה", "סיום", "סולו", "מעבר", "הקדמה", "אינטרו", "אאוטרו"}

# A new line starts at a chord once the line has this many words
_WORDS_PER_LINE = 4
# ... and at any word once it has this many
_MAX_WORDS_PER_LINE = 7


def _is_chord(token: str) -> bool:
    return bool(_CHORD.fullmatch(token)) and not has_hebrew(token)


def _letters(text: str) -> str:
    return "".join(_HEBREW_LETTERS.findall(text))


def looks_like_word_per_line(text: str) -> bool:
    """True for Hebrew lyrics with mostly one word per line and chords on lines of their own."""
    if not has_hebrew(text) or "[" in text:
        return False
    lines = [ln.strip() for ln in _BIDI_MARKS.sub("", text).split("\n") if ln.strip()]
    if len(lines) < 12:
        return False
    chords = sum(1 for ln in lines if _is_chord(ln))
    words = [ln for ln in lines if has_hebrew(ln)]
    single = sum(1 for ln in words if len(ln.split()) == 1)
    if chords < 4 or len(words) < 8:
        return False
    if single >= 0.8 * len(words):
        return True
    # Negina: a line for each run of words between chords ("לפעמים אני לבד"),
    # so a few words a line, and most chords alone on their line
    chord_lines = [ln for ln in lines if all(_is_chord(t) for t in ln.split())]
    short = sum(1 for ln in words if len(ln.split()) <= 3)
    lone = sum(1 for ln in chord_lines if len(ln.split()) == 1)
    return short >= 0.9 * len(words) and single >= 0.4 * len(words) and lone >= 0.8 * len(chord_lines)


def _joins(before: str, after: str) -> bool:
    """True if a chord between these two pieces sits inside one word."""
    if before.endswith("-") or after.startswith("-"):
        return True
    a, b = _letters(before), _letters(after)
    if not a or not b:
        return False
    return (
        a[-1] in _NON_FINAL
        or b[0] in _FINAL
        or len(a) == 1
        or len(b) == 1
        or a in _PREFIXES
    )


def _is_label(lines: list[str], k: int, prev_kind: str | None, after_gap: bool = False) -> bool:
    s = lines[k]
    if detect_section(s) is None:
        return False
    if after_gap:
        return True  # a part's name after a blank line (Negina puts one before each)
    nxt = next((ln for ln in lines[k + 1:] if ln), "")
    return (
        len(s.split()) > 1
        or s.rstrip(":") in _CLEAR_LABELS
        or s.endswith(":")
        or prev_kind in (None, "bar", "repeat", "label")
        or nxt == "|"
    )


class _Line:
    def __init__(self) -> None:
        self.words: list[str] = []  # each word with its [chords] inline
        self.after: list[str] = []  # chords after the last word

    def text(self) -> str:
        out = " ".join(self.words)
        if self.after:
            out = (out + " " if out else "") + " ".join(f"[{c}]" for c in self.after)
        return out


def word_per_line_to_inline(text: str) -> str:
    """Rebuild a word-per-line paste as inline-chord lines ("[Am]היי, אני כ[G]בר")."""
    raw = [ln.strip() for ln in _BIDI_MARKS.sub("", text).replace("\u00a0", " ").split("\n")]
    lines: list[str] = []
    gap_before: set[int] = set()  # lines that come after a blank line
    for j, ln in enumerate(raw):
        if ln:
            if j and not raw[j - 1] and lines:
                gap_before.add(len(lines))
            lines.append(ln)
    out: list[str] = []
    line = _Line()
    pending: list[str] = []  # chords waiting for the word under them
    last_piece = ""  # the last word piece on the line, to tell if a chord split it
    prev_kind: str | None = None

    def end_line() -> None:
        nonlocal line, last_piece
        line.after.extend(pending)
        pending.clear()
        if line.words or line.after:
            out.append(line.text())
        line = _Line()
        last_piece = ""

    k = 0
    while k < len(lines):
        s = lines[k]
        if _is_label(lines, k, prev_kind, k in gap_before):
            end_line()
            out.append(s.rstrip(":"))
            prev_kind = "label"
            k += 1
            continue
        if s == "|" or (s.startswith("|") and not has_hebrew(s)):
            # A row of bars, one cell per line: "|", "G", "|", "Fmaj7", "|", ..., "x4"
            end_line()
            bars: list[list[str]] = [[]]
            repeat = ""
            while k < len(lines):
                t = lines[k]
                if t.startswith("|") and not has_hebrew(t):
                    for cell in t.split("|")[1:]:
                        if bars[-1]:
                            bars.append([])
                        bars[-1].extend(tok for tok in cell.split() if _is_chord(tok))
                    k += 1
                    continue
                j = k
                while j < len(lines) and _is_chord(lines[j]):
                    j += 1
                if j > k and j < len(lines) and lines[j].startswith("|"):
                    bars[-1].extend(lines[k:j])  # chords of one bar, up to its bar line
                    k = j
                    continue
                if _REPEAT.match(t):
                    repeat = t
                    k += 1
                break
            bars = [b for b in bars if b]
            if bars:
                row = "| " + " | ".join(" ".join(b) for b in bars) + " |"
                out.append(row + (f" {repeat}" if repeat else ""))
            prev_kind = "bar"
            continue
        if _REPEAT.match(s):
            # "×6": repeat the line just sung
            if line.words:
                line.words.append(s)
            elif out:
                out[-1] = f"{out[-1]} {s}"
            end_line()
            prev_kind = "repeat"
            k += 1
            continue
        tokens = s.split()
        if tokens and all(_is_chord(t) for t in tokens):
            pending.extend(tokens)
            prev_kind = "chord"
            k += 1
            continue

        # A word, or a piece of one
        if pending:
            if len(pending) > 1 and line.words:
                # Chords with no words under them end the line; the last one
                # is over this word
                over = pending.pop()
                end_line()
                pending.append(over)
            chords = "".join(f"[{c}]" for c in pending)
            pending.clear()
            if line.words and last_piece and prev_kind == "chord" and _joins(last_piece, s):
                line.words[-1] += chords + s
            else:
                # A short piece before the chord may be the start of this word
                # ("שא" + "עשה"): keep them on one line
                if len(line.words) >= _WORDS_PER_LINE and len(_letters(last_piece)) > 2:
                    end_line()
                line.words.append(chords + s)
        else:
            if len(line.words) >= _MAX_WORDS_PER_LINE:
                end_line()
            line.words.append(s)
        last_piece = s
        prev_kind = "word"
        k += 1

    end_line()
    return "\n".join(out)
