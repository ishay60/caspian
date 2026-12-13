"""Real rhythm for a pasted tab, copied from a near-identical Guitar Pro transcription.

Off unless CASPIAN_SERVE_ARCHIVE=1 and CASPIAN_ARCHIVE_DB names a song database
built by the private archive builder (the archive is other people's
transcriptions, so it stays off the live site until that is cleared). The tab's
note columns are aligned to each transcription of the same title; only when at
least 95% of them line up are the transcription's note lengths used: below that,
tested on 3,462 songs, the copied rhythm was mostly wrong.
"""

from __future__ import annotations

import array
import difflib
import itertools
import json
import os
import re
import sqlite3
import zlib
from functools import lru_cache

from caspian.theory.pitch import NOTE_TO_PITCH

MIN_ALIGNED = 0.95
_TICKS_PER_16TH = 240   # Guitar Pro: 960 ticks a quarter note
_NOTE_COLS = ("start", "dur", "bar", "string", "fret", "flags", "velocity", "voice")
_NOTE_TYPES = ("i", "I", "i", "B", "B", "H", "B", "B")
_TIE, _DEAD = 1, 2


def enabled() -> bool:
    return os.environ.get("CASPIAN_SERVE_ARCHIVE") == "1" and os.path.isfile(os.environ.get("CASPIAN_ARCHIVE_DB", ""))


def _title_key(title: str) -> str:
    return re.sub(r"\d+$", "", re.sub(r"\W+|\(\d+\)", "", (title or "").lower()))


@lru_cache(maxsize=1)
def _db_and_titles(path: str):
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False)
    titles: dict[str, list[int]] = {}
    for sid, title in db.execute("SELECT id, title FROM songs"):
        titles.setdefault(_title_key(title), []).append(sid)
    return db, titles


def _notes(blob: bytes, n: int):
    raw = zlib.decompress(blob)
    cols = []
    at = 0
    for t in _NOTE_TYPES:
        a = array.array(t)
        size = a.itemsize * n
        a.frombytes(raw[at:at + size])
        at += size
        cols.append(list(a))
    for i in (0, 2):
        cols[i] = list(itertools.accumulate(cols[i]))
    return [dict(zip(_NOTE_COLS, r)) for r in zip(*cols)]


def _onsets(db, sid: int) -> list[list[tuple[int, tuple[int, ...]]]]:
    """Per six-string pitched track: (tick, sorted pitches) of each struck column."""
    out = []
    for tuning, capo, n, data in db.execute(
            "SELECT tuning, capo, notes, data FROM tracks WHERE song_id=? AND drums=0 AND notes>20", (sid,)):
        tun = [int(x) for x in tuning.split()]
        if len(tun) != 6:
            continue
        on: dict[int, list[int]] = {}
        for x in _notes(data, n):
            if x["voice"] == 0 and not x["flags"] & (_TIE | _DEAD) and 1 <= x["string"] <= 6:
                on.setdefault(x["start"], []).append(tun[x["string"] - 1] + x["fret"] + capo)
        out.append([(t, tuple(sorted(on[t]))) for t in sorted(on)])
    return out


def _align(xs: list[tuple[int, ...]], ys) -> dict[int, int]:
    for key in (lambda p: p, lambda p: tuple(sorted({q % 12 for q in p}))):   # exact pitches, then pitch classes
        sm = difflib.SequenceMatcher(None, [key(p) for p in xs], [key(p) for _, p in ys], autojunk=False)
        pairs = {i + k: j + k for i, j, size in sm.get_matching_blocks() for k in range(size)}
        if len(pairs) >= MIN_ALIGNED * len(xs):
            return pairs
    return pairs


def _midi(name: str) -> int | None:
    m = re.fullmatch(r"([A-Ga-g][#b]?)(-?\d)", name)
    if not m or m[1][0].upper() + m[1][1:] not in NOTE_TO_PITCH:
        return None
    return NOTE_TO_PITCH[m[1][0].upper() + m[1][1:]] + (int(m[2]) + 1) * 12


def columns(staves: list[dict]) -> list[tuple[int, ...]]:
    """The tab's note columns in play order, as the player counts them (tabToAlphaTex.ts columnTex)."""
    out = []
    for st in staves:
        tuning = [_midi(n) for n in st.get("tuning", [])]
        for ev in st.get("events", []):
            if ev.get("bar", 0) >= max(st.get("bars", 1), 1):
                continue
            ps = []
            for f in ev.get("frets", []):
                s, _, fr = f.partition(":")
                if s.isdigit() and fr.isdigit():
                    i = int(s) - 1
                    if 0 <= i < len(tuning) and tuning[i] is not None:
                        ps.append(tuning[i] + int(fr))
            if ps:
                out.append(tuple(sorted(ps)))
    return out


def find_rhythm(title: str, staves: list[dict]) -> dict | None:
    """{lengths (16ths per column), bpm, aligned} from the best transcription of this title, or None."""
    xs = columns(staves)
    if not enabled() or len(xs) < 4:
        return None
    db, titles = _db_and_titles(os.environ["CASPIAN_ARCHIVE_DB"])
    best = None
    for sid in titles.get(_title_key(title), [])[:20]:
        for ys in _onsets(db, sid):
            pairs = _align(xs, ys)
            if best is None or len(pairs) > len(best[0]):
                best = (pairs, ys, sid)
    if not best or len(best[0]) < MIN_ALIGNED * len(xs):
        return None
    pairs, ys, sid = best
    lengths = []
    for i in range(len(xs)):
        j = pairs.get(i)
        gap = ys[j + 1][0] - ys[j][0] if j is not None and j + 1 < len(ys) and pairs.get(i + 1) == j + 1 else None
        lengths.append(min(16, max(1, round(gap / _TICKS_PER_16TH))) if gap else 4)
    tempo = db.execute("SELECT tempo FROM songs WHERE id=?", (sid,)).fetchone()[0] or 90
    return {"lengths": lengths, "bpm": tempo, "aligned": round(len(pairs) / len(xs), 3)}


if __name__ == "__main__":   # local check: python -m caspian.analysis.archive_rhythm TITLE STAVES.json
    import sys
    print(find_rhythm(sys.argv[1], json.load(open(sys.argv[2]))))
