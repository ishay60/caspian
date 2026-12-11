"""Line cliché detection.

A line cliché is a stepwise line, ascending or descending, that moves against
otherwise static harmony, adding motion while the chord is sustained
(https://www.thejazzpianosite.com/jazz-piano-lessons/jazz-chord-progressions/line-cliches/).
Classic examples: Am → AmMaj7 → Am7 → Am6 (A–G#–G–F#), and the opening of
Bowie's "Life On Mars?", F → Am → Cm/Eb → D7 (F–E–Eb–D over a held C).

Chord symbols don't say which note is in which voice, so this follows chord
tones: a run is found when each chord brings in a new note a half step from
the last one, always in the same direction, at least one note is held
through every chord of the run, and no step drops more than one other note.
The held note and the small steps are what tell a line cliché apart from a
chromatic progression where everything moves.
"""

from __future__ import annotations

from caspian.models.analysis import LineCliche
from caspian.models.chord import Chord

# Three chords is the shortest run that sounds like a line (two half steps).
MIN_CHORDS = 3


def detect_line_cliches(chords: list[Chord]) -> list[LineCliche]:
    """Find line clichés in a section's chord sequence.

    Repeated chord symbols are collapsed first (a held chord is not a step).
    Runs contained in a longer run are dropped.
    """
    # Collapse repeats, remembering where each chord started.
    seq: list[tuple[int, Chord]] = []
    for i, c in enumerate(chords):
        if seq and seq[-1][1].symbol == c.symbol:
            continue
        seq.append((i, c))

    found: list[tuple[int, int, LineCliche]] = []  # (start, end) in seq, result
    for start in range(len(seq) - MIN_CHORDS + 1):
        first = seq[start][1]
        for pitch in sorted(_tones(first)):
            for step in (-1, 1):
                run = _follow(seq, start, pitch, step)
                if run is not None:
                    found.append(run)

    # Keep the longest runs; drop any run inside another.
    found.sort(key=lambda r: (-(r[1] - r[0]), r[0]))
    kept: list[tuple[int, int, LineCliche]] = []
    for s, e, lc in found:
        if any(ks <= s and e <= ke for ks, ke, _ in kept):
            continue
        kept.append((s, e, lc))
    kept.sort(key=lambda r: r[0])
    # A verse that plays its progression twice has the same cliché twice: report it once.
    unique: dict[tuple[tuple[str, ...], tuple[int, ...]], LineCliche] = {}
    for _, _, lc in kept:
        unique.setdefault((tuple(lc.chord_symbols), tuple(lc.notes)), lc)
    return list(unique.values())


def _tones(chord: Chord) -> set[int]:
    """The chord's notes, with a slash bass (Am/G#) counted as one of them."""
    return set(chord.pitches) | {chord.bass}


def _follow(
    seq: list[tuple[int, Chord]], start: int, pitch: int, step: int,
) -> tuple[int, int, LineCliche] | None:
    notes = [pitch]
    held = _tones(seq[start][1])
    end = start
    for j in range(start + 1, len(seq)):
        prev = _tones(seq[j - 1][1])
        nxt = _tones(seq[j][1])
        target = (notes[-1] + step) % 12
        # The next chord must bring the line's next note in as a new note.
        if target not in nxt or target in prev:
            break
        # The rest of the harmony holds: besides the line's own note, at most
        # one note of the chord drops out. (Cm7 → Ebm7 → Bb also climbs C–Db–D
        # over a held Bb, but Ebm7 → Bb changes three notes at once.)
        dropped = prev - nxt - {notes[-1]}
        if len(dropped) > 1:
            break
        still_held = held & nxt
        if not still_held:
            break
        held = still_held
        notes.append(target)
        end = j
    if end - start + 1 < MIN_CHORDS:
        return None
    held -= set(notes)
    if not held:
        return None
    return start, end, LineCliche(
        notes=notes,
        direction="ascending" if step > 0 else "descending",
        start_position=seq[start][0],
        chord_symbols=[c.symbol for _, c in seq[start:end + 1]],
        held_tones=sorted(held),
    )
