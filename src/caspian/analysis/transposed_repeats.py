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


def _moved(key: Key, shift: int, block: list[Chord]) -> Key:
    root = (key.root + shift) % 12
    mode = key.mode if key.mode in ("major", "natural_minor") else "major"
    return Key.from_name(_preferred_name(root, block), mode)


def find_transposed_keys(chords: list[Chord], home: Key) -> list[KeyArea]:
    """Key areas for blocks of chords that come back moved to another key.

    Returns [] unless some block of at least four chords is followed straight
    away by the same block transposed.
    """
    n = len(chords)
    for length in range(_MIN_BLOCK, n // 2 + 1):
        for start in range(0, n - 2 * length + 1):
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
            areas: list[KeyArea] = []
            if start > 0:
                areas.append(KeyArea(key=home, start=0, end=start - 1, arrival=None, approach="none"))
            for idx, (begin, key) in enumerate(blocks):
                end = blocks[idx + 1][0] - 1 if idx + 1 < len(blocks) else n - 1
                if areas and areas[-1].key.root == key.root and areas[-1].key.mode == key.mode:
                    areas[-1].end = end
                    continue
                areas.append(KeyArea(key=key, start=begin, end=end, arrival=begin, approach="none"))
            return areas if len({(a.key.root, a.key.mode) for a in areas}) > 1 else []
    return []
