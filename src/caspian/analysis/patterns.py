"""Pattern detection: repeated progressions and pedal points."""

from __future__ import annotations

from caspian.models.analysis import Pattern
from caspian.models.chord import Chord


def detect_patterns(chords: list[Chord]) -> list[Pattern]:
    """Detect higher-level patterns in a chord progression."""
    patterns: list[Pattern] = []
    patterns.extend(detect_repeated_progressions(chords))
    patterns.extend(detect_pedal_points(chords))
    return patterns


# Longest repeat looked for. The old search compared every pair of windows of
# every length (n^4 steps): one 20 KB paste with 2,000 chords in one section
# kept the server's only CPU busy for minutes (security audit, 15 Dec 2026).
# A section of up to 128 chords is searched in full, as before.
MAX_REPEAT_LENGTH = 64


def detect_repeated_progressions(chords: list[Chord], min_length: int = 2) -> list[Pattern]:
    """Detect repeated chord sequences.

    For each length, shortest first, and each start, left to right: the first
    later place the same roots and qualities come again (not overlapping). One
    report per spelled progression. Same answers as the old pairwise search,
    found with one dictionary per length.
    """
    if len(chords) < min_length * 2:
        return []

    from bisect import bisect_left

    patterns: list[Pattern] = []
    seen: set[str] = set()
    # Each (root, quality) as a small int: tuples of ints hash much faster than enums.
    codes: dict[tuple, int] = {}
    keys = [codes.setdefault((c.root, c.quality), len(codes)) for c in chords]
    n = len(chords)

    for length in range(min_length, min(n // 2, MAX_REPEAT_LENGTH) + 1):
        where: dict[tuple, list[int]] = {}
        for start in range(n - length + 1):
            where.setdefault(tuple(keys[start : start + length]), []).append(start)
        for start in range(n - length * 2 + 1):
            starts = where[tuple(keys[start : start + length])]
            i = bisect_left(starts, start + length)
            if i == len(starts):
                continue
            detail = "Repeated: " + " → ".join(c.symbol for c in chords[start : start + length])
            if detail in seen:
                continue
            seen.add(detail)
            patterns.append(Pattern(
                type="repeated_progression",
                detail=detail,
                positions=[start, starts[i]],
            ))

    return patterns


def detect_pedal_points(chords: list[Chord], min_length: int = 3) -> list[Pattern]:
    """Detect pedal points: one bass note held under changing chords.

    The same chord played again and again is not a pedal: three bars of Bbm in
    the intro of יושב על הגדר were reported as "a pedal on A#", and the AI
    write-up repeated it (live, 13 Dec 2026).
    """
    if len(chords) < min_length:
        return []

    def changing(start: int, end: int) -> bool:
        return len({(c.root, c.quality) for c in chords[start:end]}) >= 2

    patterns: list[Pattern] = []
    run_start = 0
    run_bass = chords[0].bass

    for i in range(1, len(chords)):
        if chords[i].bass == run_bass:
            continue
        else:
            run_length = i - run_start
            if run_length >= min_length and changing(run_start, i):
                from caspian.theory.pitch import note_name
                patterns.append(Pattern(
                    type="pedal_point",
                    detail=f"Pedal on {note_name(run_bass)} (positions {run_start}-{i-1})",
                    positions=list(range(run_start, i)),
                ))
            run_start = i
            run_bass = chords[i].bass

    # Check final run
    run_length = len(chords) - run_start
    if run_length >= min_length and changing(run_start, len(chords)):
        from caspian.theory.pitch import note_name
        patterns.append(Pattern(
            type="pedal_point",
            detail=f"Pedal on {note_name(run_bass)} (positions {run_start}-{len(chords)-1})",
            positions=list(range(run_start, len(chords))),
        ))

    return patterns
