"""Key changes inside one section: the same passage again, moved up or down.

A pop "truck driver's" modulation repeats the chorus a step (or half step)
higher, often several times in a row: Beyoncé's "Love On Top" goes up a half
step four times in its last choruses
(https://en.wikipedia.org/wiki/Love_On_Top,
https://en.wikipedia.org/wiki/Truck_driver%27s_gear_change). A chord sheet
often writes those choruses as one section, where they read as one key with
many borrowed chords. This finds the passages that repeat a block of chords
transposed, and gives each repeat the key moved by the same amount.
"""

from __future__ import annotations

from caspian.analysis.key_detector import _fits, _preferred_name, score_keys
from caspian.models.analysis import KeyArea
from caspian.models.chord import Chord
from caspian.models.key import Key

_MIN_BLOCK = 4
_MIN_SPAN = 6   # chords each key must last


def _shift(a: list[Chord], b: list[Chord]) -> int | None:
    """How far b is a transposed a (in semitones, 1-11), or None."""
    s = (b[0].root - a[0].root) % 12
    if s == 0:
        return None
    for x, y in zip(a, b):
        if x.quality != y.quality:
            return None
        if (y.root - x.root) % 12 != s or (y.bass - x.bass) % 12 != s:
            return None
    return s


def _same_block(a: list[Chord], b: list[Chord]) -> bool:
    return all(x.root == y.root and x.quality == y.quality and x.bass == y.bass for x, y in zip(a, b))


def _block_key(block: list[Chord], home: Key) -> Key:
    """The block's key: the section's own key if the block fits it as well as any."""
    fit = lambda k: sum(1 for c in block if _fits(c, k))
    scores = score_keys(block)
    pitch, mode = max(scores, key=scores.__getitem__)
    best = Key.from_name(_preferred_name(pitch, block), mode)
    return home if fit(home) >= fit(best) else best


_FLAT_NAMES = {1: "Db", 3: "Eb", 6: "Gb", 8: "Ab", 10: "Bb"}


def _moved(key: Key, shift: int, block: list[Chord]) -> Key:
    root = (key.root + shift) % 12
    mode = key.mode if key.mode in ("major", "natural_minor") else "major"
    if any(c.root % 12 == root for c in block):
        name = _preferred_name(root, block)
    else:
        name = _FLAT_NAMES.get(root) or _preferred_name(root, block)
    return Key.from_name(name, mode)


def find_transposed_keys(chords: list[Chord], home: Key) -> list[KeyArea]:
    """Key areas for blocks of chords that come back moved to another key.

    Returns [] unless some block of at least four chords is followed straight
    away by the same block transposed.
    """
    n = len(chords)
    for length in range(_MIN_BLOCK, n // 2 + 1):
        for start in range(0, n - 2 * length + 1):
            # Cheap test on the first chord pair before copying the blocks: the
            # copies made this search n^3 (minutes for a 2,000-chord paste).
            x, y = chords[start], chords[start + length]
            if x.quality != y.quality or (y.root - x.root) % 12 == 0 or (y.root - x.root - y.bass + x.bass) % 12:
                continue
            first = chords[start:start + length]
            if _shift(first, chords[start + length:start + 2 * length]) is None:
                continue
            # The same block played before it in the same key belongs to it.
            while start - length >= 0 and _same_block(chords[start - length:start], first):
                start -= length
            # Chain: each block followed by the next one, moved or played again.
            blocks = [(start, _block_key(first, home))]
            pos = start + length
            while pos + length <= n:
                prev = chords[pos - length:pos]
                nxt = chords[pos:pos + length]
                if _same_block(prev, nxt):
                    pos += length
                    continue
                s = _shift(prev, nxt)
                if s is None:
                    break
                blocks.append((pos, _moved(blocks[-1][1], s, nxt)))
                pos += length
            # A short block moved once is a sequence (Life On Mars?' pre-chorus,
            # Ab E+ Fm Ab7 then Db A+ Bbm Db7), not a new key: each key must
            # last a whole phrase, six chords or a block played twice.
            spans = [
                (blocks[idx + 1][0] if idx + 1 < len(blocks) else pos) - b
                for idx, (b, _) in enumerate(blocks)
            ]
            if min(spans) < _MIN_SPAN:
                continue
            areas: list[KeyArea] = []
            if start > 0:
                areas.append(KeyArea(key=home, start=0, end=start - 1, arrival=None, approach="none"))
            for idx, (begin, key) in enumerate(blocks):
                end = blocks[idx + 1][0] - 1 if idx + 1 < len(blocks) else n - 1
                if areas and areas[-1].key.root == key.root and areas[-1].key.mode == key.mode:
                    areas[-1].end = end
                    continue
                areas.append(KeyArea(key=key, start=begin, end=end, arrival=begin, approach="none"))
            if len({(a.key.root, a.key.mode) for a in areas}) < 2:
                return []
            # Each key must explain its chords (Giant Steps' cycle of two-bar
            # keys isn't a passage moved whole).
            if any(_fit(chords[a.start:a.end + 1], a.key) < _MIN_FIT * (a.end - a.start + 1)
                   for a in areas):
                return []
            return areas
    return []


_MIN_PART = 8      # chords each key must last
_SWITCH_COST = 4   # misfit chords a key change must save
_MIN_FIT = 0.75    # share of a stretch's chords that must fit its key


def _fit(chords: list[Chord], key: Key) -> int:
    return sum(1 for c in chords if _fits(c, key))


def find_key_segments(chords: list[Chord], home: Key) -> list[KeyArea]:
    """Long stretches of one section in different keys (a song that moves up a
    half step for each verse without a new section heading), as key areas.

    Each chord costs 1 in a key it doesn't fit; changing key costs
    _SWITCH_COST. The cheapest path through the keys (Viterbi) keeps the
    section's key unless a stretch of chords is clearly in another one.
    Relative keys share their notes, so the path never moves between them.
    """
    n = len(chords)
    if n < 2 * _MIN_PART:
        return []
    names = {c.root % 12: c.root_name for c in chords}
    keys = [home] + [
        Key.from_name(names.get(r) or _FLAT_NAMES.get(r) or _preferred_name(r, chords), m)
        for r in range(12) for m in ("major", "natural_minor")
        if not (r == home.root and m == home.mode)
    ]
    fits = [[0 if _fits(c, k) else 1 for k in keys] for c in chords]
    cost = [fits[0][j] + (0 if j == 0 else _SWITCH_COST) for j in range(len(keys))]
    back: list[list[int]] = []
    for i in range(1, n):
        best_j = min(range(len(keys)), key=cost.__getitem__)
        row, new = [], []
        for j in range(len(keys)):
            stay, move = cost[j], cost[best_j] + _SWITCH_COST
            if stay <= move:
                new.append(stay + fits[i][j]); row.append(j)
            else:
                new.append(move + fits[i][j]); row.append(best_j)
        cost, back = new, back + [row]
    j = min(range(len(keys)), key=lambda x: (cost[x], x != 0))
    path = [j]
    for row in reversed(back):
        j = row[j]
        path.append(j)
    path.reverse()
    runs: list[list[int]] = []   # [start, end, key index]
    for i, j in enumerate(path):
        if runs and runs[-1][2] == j:
            runs[-1][1] = i
        else:
            runs.append([i, i, j])
    if len(runs) < 2 or any(e - b + 1 < _MIN_PART for b, e, _ in runs):
        return []
    # Each stretch must sit well in its key: a section that changes key every
    # bar or two (Giant Steps) has no long stretch in one key.
    if any(_fit(chords[b:e + 1], keys[j]) < _MIN_FIT * (e - b + 1) for b, e, j in runs):
        return []
    areas: list[KeyArea] = []
    for idx, (b, e, j) in enumerate(runs):
        key = keys[j] if idx == 0 else _major_or_minor(keys[j], chords[b:e + 1])
        areas.append(KeyArea(key=key, start=b, end=e, arrival=None if idx == 0 else b, approach="none"))
    return areas


def _major_or_minor(key: Key, chords: list[Chord]) -> Key:
    """A key or its relative (same notes), whichever the chords lean to."""
    rel_root = (key.root + 9) % 12 if key.mode == "major" else (key.root + 3) % 12
    rel_mode = "natural_minor" if key.mode == "major" else "major"
    scores = score_keys(chords)
    if scores.get((rel_root, rel_mode), 0.0) > scores.get((key.root, key.mode), 0.0):
        return Key.from_name(
            next((c.root_name for c in chords if c.root % 12 == rel_root), None)
            or _FLAT_NAMES.get(rel_root) or _preferred_name(rel_root, chords), rel_mode)
    return key
