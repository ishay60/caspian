"""Short stays in other keys inside one section, and cycles of keys a major third apart.

A dominant seventh that resolves down a fifth makes its target sound like a
tonic for a moment (a tonicization), and a minor seventh a fifth above the
dominant, ii–V–I, does it more strongly. When the targets are chords that
don't belong to the section's key, the music is in a different key for a bar
or two: "Giant Steps" goes D7 → Gmaj7, Bb7 → Ebmaj7, F#7 → Bmaj7, so it moves
through B, G and Eb rather than staying in one key
(https://en.wikipedia.org/wiki/Coltrane_changes).

When three of those keys are a major third apart they divide the octave into
three equal parts (an augmented triad of key centres). That is the Coltrane
cycle; on the circle of fifths the three keys make a triangle
(https://www.everythingjazz.com/story/circle-of-fifths-the-harmony-of-john-coltranes-giant-steps-explained/).
"""

from __future__ import annotations

from caspian.models.analysis import KeyArea, KeyCycle
from caspian.models.chord import Chord, ChordQuality
from caspian.models.key import Key
from caspian.theory.circle_of_fifths import is_major_third_cycle
from caspian.theory.scales import is_diatonic
from caspian.analysis.key_detector import _supports

_TONIC_MAJOR = {ChordQuality.MAJOR, ChordQuality.MAJOR7, ChordQuality.MAJOR6}
_TONIC_MINOR = {ChordQuality.MINOR, ChordQuality.MINOR6, ChordQuality.MINOR7, ChordQuality.MINOR_MAJOR7}
_TWO = {ChordQuality.MINOR7, ChordQuality.HALF_DIMINISHED, ChordQuality.MINOR}

# A section needs at least this many tonicized keys outside its own key
# before its bars are read as moving through keys. One V7/x is a secondary
# dominant, which the per-chord analysis already names.
_MIN_FOREIGN_KEYS = 2


def _resolves(dominant: Chord, target: Chord) -> bool:
    """A dominant seventh going down a fifth to a chord that can be a tonic."""
    if dominant.quality != ChordQuality.DOMINANT7:
        return False
    if (dominant.root + 5) % 12 != target.root:
        return False
    return target.quality in _TONIC_MAJOR or target.quality in _TONIC_MINOR


def _is_two_of(two: Chord, dominant: Chord) -> bool:
    """ii of the dominant's target: a minor chord a fifth above the dominant."""
    return two.quality in _TWO and (two.root + 5) % 12 == dominant.root


def _key_of(target: Chord) -> Key:
    mode = "major" if target.quality in _TONIC_MAJOR else "natural_minor"
    return Key.from_name(target.root_name, mode)


def find_key_areas(chords: list[Chord], home: Key) -> list[KeyArea]:
    """The keys a section passes through, as runs of chords.

    Returns [] unless the section tonicizes at least two chords that are not
    in its own key; a section in one key with a secondary dominant or two
    stays in that key.
    """
    n = len(chords)
    if n < 3:
        return []

    # Arrivals: index of the target → (index the approach starts at, approach).
    arrivals: dict[int, tuple[int, str]] = {}
    for i in range(1, n):
        if not _resolves(chords[i - 1], chords[i]):
            continue
        if i >= 2 and _is_two_of(chords[i - 2], chords[i - 1]):
            arrivals[i] = (i - 2, "ii–V–I")
        else:
            arrivals[i] = (i - 1, "V7–I")

    # An arrival on the home tonic in the other mode (Em in a song in E major)
    # is the parallel key: mode mixture on the same tonic, not another key
    # (https://en.wikipedia.org/wiki/Parallel_key). It stays in the home key.
    foreign = {
        chords[i].root for i in arrivals
        if not is_diatonic(chords[i], home) and chords[i].root % 12 != home.root % 12
    }
    # One full ii–V–I into a chord outside the key, whose ii is outside the key
    # too, is a key change of its own: Blue Bossa's Ebm7 Ab7 Dbmaj7 is a
    # ii–V–I in Db major inside a tune in C minor
    # (https://www.jazzadvice.com/jazz-standards/blue-bossa/).
    full_cadence = any(
        approach == "ii–V–I"
        and not is_diatonic(chords[i], home)
        and not is_diatonic(chords[begin], home)
        and chords[i].quality in _TONIC_MAJOR | _TONIC_MINOR
        for i, (begin, approach) in arrivals.items()
    )
    if len(foreign) < _MIN_FOREIGN_KEYS and not full_cadence:
        return []

    targets = {chords[i].root for i in arrivals}
    # A tonic chord that is the target of an arrival somewhere else in the
    # section starts its key there too, even without an approach: Giant Steps
    # opens on Bmaj7, which F#7 resolves to later.
    starts: dict[int, tuple[int, str]] = dict(arrivals)
    for i, c in enumerate(chords):
        if i in starts or c.root not in targets or c.quality not in _TONIC_MAJOR | _TONIC_MINOR:
            continue
        if any(begin <= i < tgt for tgt, (begin, _) in arrivals.items()):
            continue  # it is the ii of an approach
        if i > 0 and chords[i - 1].root == c.root and chords[i - 1].quality == c.quality:
            continue  # the same chord again
        if i > 0:
            # Mid-section, a chord with no V7 or ii–V before it doesn't change
            # the key on its own: it belongs to the key around it (Cm7 in "All
            # the Things You Are" is the vi of the Eb that follows, and the C,
            # Am and E chords of "Michelle" stay in one key).
            continue
        starts[i] = (i, "none")

    keys: dict[int, Key] = {
        t: home if chords[t].root % 12 == home.root % 12 else _key_of(chords[t]) for t in starts
    }
    # A ii–V into one of the section's keys that goes somewhere else (Giant
    # Steps' C#m7 F#7 at the end of a chorus, then D7 at the top of the next)
    # still points at that key: it is the turnaround to it, not a move in the
    # key before. Its key area is the ii–V, with no arrival.
    covered = {i for tgt, (begin, _) in arrivals.items() for i in range(begin, tgt + 1)}
    major_targets = {chords[i].root: _key_of(chords[i]) for i in arrivals}
    for i in range(n - 2):
        two, five = chords[i], chords[i + 1]
        if i in covered or i + 1 in covered or five.quality != ChordQuality.DOMINANT7:
            continue
        if not _is_two_of(two, five):
            continue
        target = (five.root + 5) % 12
        if target not in major_targets or (i + 2) in arrivals:
            continue
        starts[-(i + 1)] = (i, "ii–V")   # negative: no arrival chord
        keys[-(i + 1)] = major_targets[target]

    areas: list[KeyArea] = []
    order = sorted(starts.items(), key=lambda kv: kv[1][0])
    for idx, (target, (begin, approach)) in enumerate(order):
        nxt = order[idx + 1][1][0] if idx + 1 < len(order) else n
        key = keys[target]
        if target < 0:
            target = None
        if areas and areas[-1].key.root == key.root and areas[-1].key.mode == key.mode:
            areas[-1].end = nxt - 1
            continue
        areas.append(KeyArea(
            key=key, start=begin, end=nxt - 1, arrival=target, approach=approach,
        ))
    # A section that ends on a ii–V or V7 into one of its keys turns back to
    # that key at the top of the form (Giant Steps ends C#m7 F#7, back to B).
    last = chords[-1]
    if areas and last.quality == ChordQuality.DOMINANT7 and (last.root + 5) % 12 in targets:
        begin = n - 2 if n >= 2 and _is_two_of(chords[n - 2], last) else n - 1
        if begin > areas[-1].start:
            target_root = (last.root + 5) % 12
            target_area = next(a for a in areas if a.key.root == target_root)
            areas[-1].end = begin - 1
            areas.append(KeyArea(
                key=target_area.key, start=begin, end=n - 1, arrival=None,
                approach="ii–V" if begin == n - 2 else "V7",
            ))
    areas = _drop_passing_tonicizations(areas, chords, home)
    # Chords before the first key area stay in the section's key.
    return areas


def _drop_passing_tonicizations(areas: list[KeyArea], chords: list[Chord], home: Key) -> list[KeyArea]:
    """Keep a stay in another key only while its chords belong to that key.

    A key area ends at the last chord that fits its key; the chords after it
    go back to the section's key. A V7–I that is left straight away for chords
    of the home key (Michelle's G7 → C, then B7 Am Em in E) is a
    tonicization, a passing secondary dominant, not a stay in C
    (https://en.wikipedia.org/wiki/Tonicization): drop it, so the chords keep
    their reading in the section's key. Areas that run into the next key
    (Giant Steps' D7 G | Bb7 Eb, or "All the Things You Are"'s G7 Cmaj7 then
    Cm7 Fm7 Bb7 into Eb) are kept.
    """
    n = len(chords)
    parallel = Key.from_name(home.root_name, "natural_minor" if home.mode == "major" else "major")
    kept: list[KeyArea] = []
    for idx, area in enumerate(areas):
        if area.arrival is None or (area.key.root == home.root and area.key.mode == home.mode):
            kept.append(area)
            continue
        end = area.arrival
        while end + 1 <= area.end and _supports(chords[end + 1], area.key):
            end += 1
        nxt = areas[idx + 1].start if idx + 1 < len(areas) else n
        after = chords[end + 1:min(end + 3, nxt)]
        # Two home chords, or the section's last chord; fewer before the next
        # key area means the music runs on into that key.
        enough = len(after) == 2 or (after and nxt == n and end + 1 + len(after) == n)
        back_home = bool(enough) and all(
            _supports(c, home) or _supports(c, parallel) for c in after
        )
        if back_home and end == area.arrival:
            continue  # V7–I or ii–V–I, then straight back home
        area.end = end
        kept.append(area)
    if not any(a.key.root != home.root or a.key.mode != home.mode for a in kept):
        return []
    return kept


def find_key_cycle(areas: list[KeyArea], chords: list[Chord]) -> KeyCycle | None:
    """Three of the section's keys a major third apart, if they are there."""
    major_roots = {a.key.root for a in areas if a.key.mode == "major"}
    trio = is_major_third_cycle(major_roots)
    if trio is None:
        return None
    in_cycle = [a for a in areas if a.key.root in trio and a.key.mode == "major"]
    moves: list[str] = []
    for a, b in zip(in_cycle, in_cycle[1:]):
        up = (b.key.root - a.key.root) % 12
        if up == 8:
            moves.append("down")
        elif up == 4:
            moves.append("up")
    names: dict[int, str] = {}
    for a in in_cycle:
        names.setdefault(a.key.root, a.key.root_name)
    first = in_cycle[0].key.root
    # Name the keys in the order the music first reaches them.
    ordered = [names[r] for r in dict.fromkeys(a.key.root for a in in_cycle)]
    return KeyCycle(
        interval="major_third",
        keys=ordered,
        moves=moves,
        start_root=first,
        detail=(
            f"Keys a major third apart: {', '.join(ordered)}. Each is reached by its own "
            "V7 or ii–V, so the music changes key instead of staying in one."
        ),
    )


def local_key_for(index: int, areas: list[KeyArea]) -> KeyArea | None:
    """The key area a chord belongs to, by its index in the section."""
    for a in areas:
        if a.start <= index <= a.end:
            return a
    return None
