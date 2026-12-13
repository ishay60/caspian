"""Which mode a passage sounds in, read from its chords.

A chord sheet names a key as major or minor, but many songs live in another
of the modes: the chord that only that mode has (its "signature" chord) keeps
coming back and resolves home. The readings follow the modal schemas of Open
Music Theory, "Modal Schemas"
(https://viva.pressbooks.pub/openmusictheory/chapter/modal-schemas/):

* Mixolydian: major tonic with the major bVII (I–bVII, bVII–IV–I).
* Dorian: minor tonic with the major IV (i–IV, "Oye Como Va", "Get Lucky").
* Lydian: major tonic with the major II (I–II, II–IV–I: "Sara", "Forget You").
* Aeolian: minor tonic with bVI and bVII and no major V (i–bVII–bVI–bVII,
  bVI–bVII–i).
* Phrygian: minor tonic with the major bII going back to it (Em–F in Iron
  Maiden's "Remember Tomorrow", i–bII per
  https://www.dummies.com/art-center/music/guitar/how-to-play-the-guitar-in-phrygian-mode/).
* Phrygian dominant (Freygish, Hijaz, Ahava Rabbah): a major tonic with bII,
  iv and vii, the "Jewish scale" of Hava Nagila (G – Cm – G – Fm – G, verse
  in G Phrygian dominant at
  https://www.hooktheory.com/theorytab/view/abraham-zevi-idelsohn/hava-nagila;
  chords I, bII, iv, vii per https://en.wikipedia.org/wiki/Phrygian_dominant_scale).
  A chord sheet usually writes it as the minor key a fifth below (G Cm Fm
  reads as C minor), so the reading names its own tonic: the V of that key.

The key and numerals stay as the sheet's major/minor key; this names the mode
a player would hear, which chords show it, and where the mode's home is.
"""

from __future__ import annotations

from caspian.models.analysis import ModeReading
from caspian.models.chord import Chord, ChordQuality
from caspian.models.key import Key
from caspian.analysis.modal_color import modal_color
from caspian.theory.pitch import note_name

MODES = ("mixolydian", "dorian", "lydian", "aeolian", "phrygian", "phrygian_dominant")

# Intervals above the tonic, for the modes Key's SCALES does not list.
_SCALE = {
    "major": (0, 2, 4, 5, 7, 9, 11),
    "natural_minor": (0, 2, 3, 5, 7, 8, 10),
    "mixolydian": (0, 2, 4, 5, 7, 9, 10),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
    "lydian": (0, 2, 4, 6, 7, 9, 11),
    "aeolian": (0, 2, 3, 5, 7, 8, 10),
    "phrygian": (0, 1, 3, 5, 7, 8, 10),
    "phrygian_dominant": (0, 1, 4, 5, 7, 8, 10),
}

# The signature chord's numeral, as the reading names it.
_SIGNATURE = {
    "mixolydian": "bVII",
    "dorian": "IV",
    "lydian": "II",
    "aeolian": "bVI bVII",
    "phrygian": "bII",
    "phrygian_dominant": "bII iv vii",
}

# A signature chord must come back: at least twice, and this share of the chords.
_MIN_COUNT = 2
_MIN_SHARE = {"lydian": 0.1, "phrygian": 0.1, "aeolian": 0.15}
# Chords that fit the mode's scale, of all the passage's chords.
_MODE_FIT = 0.8


def _has(c: Chord, step: int) -> bool:
    return (c.root + step) % 12 in {p % 12 for p in c.pitches}


def _major(c: Chord) -> bool:
    """A major triad or seventh chord: has the major third, and no minor third."""
    return _has(c, 4) and not _has(c, 3) and c.quality not in (ChordQuality.AUGMENTED,)


def _minor(c: Chord) -> bool:
    return _has(c, 3) and not _has(c, 4) and not _has(c, 6)


def _power(c: Chord) -> bool:
    return not _has(c, 3) and not _has(c, 4)


def _at(c: Chord, tonic: int, step: int) -> bool:
    return c.root % 12 == (tonic + step) % 12


def _fits(c: Chord, tonic: int, mode: str) -> bool:
    scale = {(tonic + s) % 12 for s in _SCALE[mode]}
    return all(p % 12 in scale for p in c.pitches)


def _fit_share(chords: list[Chord], tonic: int, mode: str) -> float:
    return sum(1 for c in chords if _fits(c, tonic, mode)) / len(chords)


def _next_chord(chords: list[Chord], i: int) -> Chord | None:
    """The next chord with another root."""
    for c in chords[i + 1:]:
        if c.root % 12 != chords[i].root % 12:
            return c
    return None


def _next_root(chords: list[Chord], i: int) -> int | None:
    """The root of the next chord with another root."""
    for c in chords[i + 1:]:
        if c.root % 12 != chords[i].root % 12:
            return c.root % 12
    return None


def _enough(n: int, mode: str, total: int) -> bool:
    return n >= max(_MIN_COUNT, _MIN_SHARE[mode] * total)


def _name(pitch: int, chords: list[Chord], key: Key) -> str:
    """The tonic spelled as the chords spell it (Ab, not G#, when a chord says Ab)."""
    for c in chords:
        if c.root % 12 == pitch:
            return c.root_name
    if pitch == key.root % 12:
        return key.root_name
    return note_name(pitch)


def _reading(mode: str, tonic: int, positions: list[int], chords: list[Chord], key: Key) -> ModeReading:
    return ModeReading(mode=mode, tonic=tonic, tonic_name=_name(tonic, chords, key),
                       signature=_SIGNATURE[mode], positions=positions)


def _signature_at(chords: list[Chord], t: int, step: int) -> list[int]:
    return [i for i, c in enumerate(chords) if _at(c, t, step) and _major(c)]


def _centred(chords: list[Chord], t: int) -> bool:
    """The tonic is home: it opens or closes the passage and is about as
    common as any chord (Gb Fm Bbm Ab in Bb minor is not Gb Lydian)."""
    counts: dict[int, int] = {}
    for c in chords:
        counts[c.root % 12] = counts.get(c.root % 12, 0) + 1
    if t % 12 not in (chords[0].root % 12, chords[-1].root % 12):
        return False
    return counts.get(t % 12, 0) >= 0.7 * max(counts.values())


def signature_positions(chords: list[Chord], reading: ModeReading) -> list[int]:
    """Where a mode's signature chords sit in a list of chords (a section of
    a song whose mode was read over the whole song)."""
    t = reading.tonic
    if reading.mode == "phrygian_dominant":
        return [i for i, c in enumerate(chords)
                if (_at(c, t, 1) and _major(c)) or ((_at(c, t, 5) or _at(c, t, 10)) and _minor(c))]
    if reading.mode == "phrygian":
        return [i for i, c in enumerate(chords) if _at(c, t, 1) and (_major(c) or _power(c))]
    steps = {"mixolydian": (10,), "dorian": (5,), "lydian": (2,), "aeolian": (8, 10)}[reading.mode]
    return [i for i, c in enumerate(chords) if any(_at(c, t, s) for s in steps) and _major(c)
            and not (reading.mode == "lydian" and _has(c, 10))]


def _lydian(chords: list[Chord], t: int) -> list[int] | None:
    if not _centred(chords, t):
        return None
    # A Lydian II is a plain major chord that goes back to I or on to IV
    # (I–II, II–IV–I). A II7, or a II going to V, is the V of V.
    sign = [
        i for i, c in enumerate(chords)
        if _at(c, t, 2) and _major(c) and not _has(c, 10)
        and _next_root(chords, i) in (t % 12, (t + 5) % 12)
    ]
    if not _enough(len(sign), "lydian", len(chords)):
        return None
    if any(_at(c, t, 7) and _major(c) and _next_root(chords, i) == t % 12 for i, c in enumerate(chords)):
        return None   # V–I cadences: a major key whose II is a passing V/V
    return sign if _fit_share(chords, t, "lydian") >= 0.7 else None


def _phrygian(chords: list[Chord], t: int) -> list[int] | None:
    if not _centred(chords, t):
        return None
    # bII going straight back to a minor (or power-chord) tonic: Em–F–Em.
    sign = [i for i, c in enumerate(chords)
            if _at(c, t, 1) and (_major(c) or _power(c)) and _next_root(chords, i) == t % 12]
    if not _enough(len(sign), "phrygian", len(chords)):
        return None
    if any(_at(c, t, 7) and _major(c) for c in chords):
        return None   # a major V makes it harmonic minor with a Neapolitan colour
    tonics = [c for c in chords if _at(c, t, 0)]
    if not tonics or not all(_minor(c) or _power(c) for c in tonics):
        return None
    return sign if _fit_share(chords, t, "phrygian") >= _MODE_FIT else None


def _aeolian(chords: list[Chord], t: int) -> list[int] | None:
    if not _centred(chords, t):
        return None
    six = [i for i, c in enumerate(chords) if _at(c, t, 8) and _major(c)]
    seven = [i for i, c in enumerate(chords) if _at(c, t, 10) and _major(c)]
    if not six or not seven or not _enough(len(six) + len(seven), "aeolian", len(chords)):
        return None
    # The major V (harmonic minor) and the major IV (Dorian) are not Aeolian.
    if any((_at(c, t, 7) or _at(c, t, 5)) and _major(c) for c in chords):
        return None
    if any(_at(c, t, 1) and _major(c) for c in chords):
        return None
    if _fit_share(chords, t, "aeolian") < _MODE_FIT:
        return None
    return sorted(six + seven)


def _phrygian_dominant(chords: list[Chord], t: int) -> list[int] | None:
    """Freygish on the major chord t: its bII (into it), iv and vii."""
    # Count chord changes, not bars: B7 B7/D# is one arrival on B.
    runs = [c for i, c in enumerate(chords) if i == 0 or c.root % 12 != chords[i - 1].root % 12]
    home = [c for c in runs if _at(c, t, 0) and _major(c)]
    if not home:
        return None
    into = [i for i, c in enumerate(chords)
            if _at(c, t, 1) and _major(c) and _next_root(chords, i) == t % 12]
    sevenths = [i for i, c in enumerate(chords) if _at(c, t, 10) and _minor(c)]
    others = [i for i, c in enumerate(chords) if (_at(c, t, 5) or _at(c, t, 10)) and _minor(c)]
    # The minor chord a fifth below must not outweigh it: otherwise t is just
    # the V of that minor key (Fm C7 Bbm stays in F minor).
    below = sum(1 for c in runs if _at(c, t, 5) and _minor(c))
    # A V that resolves to its minor i (B7 -> Em after Em D C B7, the
    # Andalusian descent in "Master of Puppets") is that key's dominant.
    resolves = sum(1 for i, c in enumerate(chords)
                   if _at(c, t, 0) and _major(c) and (n := _next_chord(chords, i)) is not None
                   and _at(n, t, 5) and _minor(n))
    framed = _at(chords[0], t, 0) and _at(chords[-1], t, 0) and _major(chords[-1])
    if len(into) >= _MIN_COUNT and len(home) > below and 2 * resolves < len(into):
        pass                                   # F -> E, F -> E: the Hijaz cadence
    elif framed and len(home) >= below and (sevenths or into):
        # G Cm G Fm G: opens and closes on it, with the minor vii (Fm in G)
        # that no major key has. I – iv – I alone is a major key's minor
        # plagal (A Dm A in a gospel song), not Freygish.
        pass
    else:
        return None
    if len(home) < 0.25 * len(runs):
        return None
    if _fit_share(chords, t, "phrygian_dominant") < _MODE_FIT:
        return None
    return sorted(set(into + others))


def _count_major(chords: list[Chord], root: int) -> int:
    return sum(1 for c in chords if c.root % 12 == root and _major(c))


def detect_mode(chords: list[Chord], key: Key) -> ModeReading | None:
    """The mode the chords sound in, read against the sheet's key, or None
    when they sound plainly major, minor or harmonic minor."""
    if len(chords) < 4:
        return None
    t = key.root % 12
    # Mixolydian and Dorian keep the rules the song-wide "feel" label had
    # (modal_color, with its tests), so the label does not change for them.
    color = modal_color(chords, key)
    if color == "mixolydian" and _count_major(chords, (t + 7) % 12) > _count_major(chords, (t + 10) % 12):
        # More major V than bVII (Take On Me's bridge, C#m G C#m G Bm E ...
        # in A): the bVII is a borrowed colour inside plain major, not a mode.
        color = None
    if color == "mixolydian":
        return _reading(color, t, _signature_at(chords, t, 10), chords, key)
    if key.mode == "major":
        pos = _lydian(chords, t)
        if pos:
            return _reading("lydian", t, pos, chords, key)
    elif key.mode not in ("natural_minor", "harmonic_minor"):
        return None
    # Freygish names its own home, a major chord: usually the minor key's V
    # (G Cm Fm reads as C minor), sometimes another chord of a section that
    # sits on it (F E E Dm in an A minor song). Most common candidate first.
    majors: dict[int, int] = {}
    for c in chords:
        if _major(c):
            majors[c.root % 12] = majors.get(c.root % 12, 0) + 1
    for cand in sorted(majors, key=lambda r: (-majors[r], r != (t + 7) % 12, r != t)):
        pos = _phrygian_dominant(chords, cand)
        if pos:
            return _reading("phrygian_dominant", cand, pos, chords, key)
    if key.mode == "major":
        return None
    if color == "dorian":
        return _reading(color, t, _signature_at(chords, t, 5), chords, key)
    for mode, test in (("phrygian", _phrygian), ("aeolian", _aeolian)):
        pos = test(chords, t)
        if pos:
            return _reading(mode, t, pos, chords, key)
    return None
