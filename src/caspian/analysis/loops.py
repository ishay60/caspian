"""Repeating chord loops, and what they change about "deceptive" V → vi.

A cadence is the end of a phrase (https://en.wikipedia.org/wiki/Cadence).
In a pop loop such as I–V–vi–IV (C G Am F, "No Woman No Cry"), V → vi is
the loop moving on, not a phrase ending that dodges the tonic: Open Music
Theory's four-chord schemas chapter names V–vi a deceptive cadence only in
the rotation that ends on it, IV–I–V–vi
(https://viva.pressbooks.pub/openmusictheory/chapter/4-chord-schemas/).
So inside a loop, V → vi is flagged only where it ends the loop's unit, and
only the first time; every other pass is marked as part of the loop.
"""

from __future__ import annotations

from caspian.models.analysis import AnalysisInterpretation, ChordAnalysis


def find_loop(symbols: list[str], i: int, max_period: int = 8) -> tuple[int, int] | None:
    """The (start, period) of a loop that repeats at least twice in a row and
    covers positions i and i + 1, shortest period first; None if none does.
    The start is where that loop is first heard."""
    n = len(symbols)
    for p in range(2, max_period + 1):
        # Every window of two passes that holds i and i + 1.
        for a in range(max(0, i + 2 - 2 * p), min(i, n - 2 * p) + 1):
            if all(symbols[a + k] == symbols[a + k + p] for k in range(p)):
                if len(set(symbols[a:a + p])) < 2:
                    continue
                start = a
                while start - 1 >= 0 and start - 1 + p < n and symbols[start - 1] == symbols[start - 1 + p]:
                    start -= 1
                return start, p
    return None


def quiet_loop_deceptives(chords: list[ChordAnalysis]) -> None:
    """Drop the "deceptive" flag from V → vi moves that are a loop repeating."""
    symbols = [ca.chord.symbol for ca in chords]
    first_kept: set[tuple[int, int, str]] = set()
    for i, ca in enumerate(chords):
        if not ca.deceptive_resolution or i + 1 >= len(chords):
            continue
        loop = find_loop(symbols, i)
        if loop is None:
            continue
        start, p = loop
        unit = symbols[start:start + p]
        ends_unit = (i + 1 - start) % p == p - 1
        ident = (start, p, symbols[i])
        if ends_unit and ident not in first_kept:
            first_kept.add(ident)   # the loop's own cadence, said once
            continue
        ca.deceptive_resolution = None
        ca.interpretations.append(AnalysisInterpretation(
            type="loop",
            detail=(
                f"{symbols[i]} → {symbols[i + 1]} is part of the repeating loop "
                f"{' '.join(unit)}, not a deceptive cadence"
            ),
            confidence=0.9,
        ))
