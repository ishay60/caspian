"""The capo fret a chord sheet names in its text ("Capo III", "capo on 2nd fret")."""

from __future__ import annotations

import re

_ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7,
          "VIII": 8, "IX": 9, "X": 10, "XI": 11}
_CAPO_RE = re.compile(
    r"\bcapo\s*(?:on\s*)?(?:the\s*)?(?:fret\s*)?[:\-]?\s*(\d{1,2}|[IVX]{1,4})(?:st|nd|rd|th)?\b",
    re.IGNORECASE,
)
_NO_CAPO_RE = re.compile(r"\bno\s+capo\b|\bwithout\s+(?:a\s+)?capo\b", re.IGNORECASE)


def capo_from_text(text: str, head_lines: int = 15) -> int:
    """The capo fret named near the top of a sheet, or 0.

    Only the first lines count: further down a sheet often lists other capo
    positions as alternatives ("Capo V: D = C"), which are not how it is written.
    """
    head = "\n".join(text.replace("\r\n", "\n").split("\n")[:head_lines])
    head = re.sub(r"\[/?(?:ch|tab)\]", "", head)
    if _NO_CAPO_RE.search(head):
        return 0
    m = _CAPO_RE.search(head)
    if not m:
        return 0
    raw = m.group(1).upper()
    fret = int(raw) if raw.isdigit() else _ROMAN.get(raw, 0)
    return fret if 0 < fret < 12 else 0
