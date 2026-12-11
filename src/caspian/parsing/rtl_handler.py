"""RTL/LTR handling for Hebrew chord charts.

Critical rule:
- Lines WITH Hebrew lyrics: chords read RIGHT to LEFT (RTL)
- Lines WITHOUT Hebrew (intros, instrumentals): chords read LEFT to RIGHT (LTR)
"""

from __future__ import annotations

import re

HEBREW_PATTERN = re.compile(r"[\u0590-\u05FF]")

_INSTRUMENTAL_KEYWORDS = frozenset([
    "intro", "outro", "instrumental", "solo",
    "פתיחה", "סיום", "סולו",
])


def has_hebrew(text: str) -> bool:
    """Check if text contains Hebrew characters."""
    return bool(HEBREW_PATTERN.search(text))


def normalize_chord_order(chords: list[str], context: str) -> list[str]:
    """Return chords in chronological performance order.

    Given chords as they appear visually (left to right on screen)
    and context text:
    - If context contains Hebrew → visual order is RTL → reverse for chronological
    - If context is ASCII only → visual order is already LTR/chronological
    """
    if has_hebrew(context):
        return list(reversed(chords))
    return list(chords)


def detect_section_type(header: str) -> str:
    """Detect if a section header implies instrumental (LTR) or vocal (RTL).

    Returns 'instrumental' or 'vocal'.
    """
    header_lower = header.lower().strip("[] ")
    for kw in _INSTRUMENTAL_KEYWORDS:
        if kw in header_lower:
            return "instrumental"
    return "vocal"


def rtl_chord_columns(lyrics: str, chords: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Turn chord positions given as lyric indices into chord-row columns for RTL lines.

    *chords* are ``(index into lyrics, symbol)`` in reading order (an index of
    ``len(lyrics)`` means after the last word). Hebrew chord rows from Tab4u
    are right-aligned with the lyrics, so the Play view reads a column from
    the right edge of the row (frontend ``lineSegments``). This gives each
    chord the column that the Play view maps back to its index, without
    widening the row (which would shift every other chord).
    """
    n_lyrics = len(lyrics)
    out: list[tuple[int, str]] = []
    trailing = 0  # chords after the last word: off the left edge, in reading order
    for index, sym in chords:
        if index >= n_lyrics:
            col = trailing - len(sym)
            trailing = col - 1
        else:
            # lyrics[index] sits at column n-1-index of a right-aligned row; the
            # Play view takes a chord's middle character as its column.
            col = min(n_lyrics - 1 - index - len(sym) // 2, n_lyrics - len(sym))
            if out and out[-1][0] <= col:
                col = out[-1][0] - 1  # same spot as the previous chord: keep reading order
        out.append((col, sym))
    return out
