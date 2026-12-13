"""Whether a song in a major or minor key has a Mixolydian or Dorian sound.

Rock in a major key often leans on the major chord a whole step below the
tonic, bVII (D – C – G in "Sweet Home Alabama" and "Norwegian Wood", both
listed as Mixolydian at https://en.wikipedia.org/wiki/Mixolydian_mode); a
minor-key song that keeps the major IV (Am7 – D7 in "Oye Como Va") has the
raised 6th of Dorian (https://en.wikipedia.org/wiki/Dorian_mode). The key and
numerals stay major/minor; this names the mode a player would call the song.
"""

from __future__ import annotations

from caspian.models.chord import Chord, ChordQuality
from caspian.models.key import Key
from caspian.theory.scales import is_diatonic

_MAJOR_FAMILY = {ChordQuality.MAJOR, ChordQuality.MAJOR7, ChordQuality.MAJOR6, ChordQuality.DOMINANT7}

# The signature chord must be at least this share of the chords (and twice),
# and most chords outside the key must belong to the mode. Dorian's IV is
# rarer (once a verse in "Scarborough Fair") but must go back to i.
_MIN_SHARE = {"mixolydian": 0.1, "dorian": 0.05}
_MIN_COUNT = 2
_MODE_SHARE = 0.6


def _is_minor_dominant(chord: Chord, key: Key) -> bool:
    return (key.mode == "natural_minor" and chord.root % 12 == (key.root + 7) % 12
            and chord.quality in (ChordQuality.MAJOR, ChordQuality.DOMINANT7))


def _next_is_tonic(chords: list[Chord], i: int, key: Key) -> bool:
    """Whether the next chord with another root is the home tonic."""
    for c in chords[i + 1:]:
        if c.root % 12 != chords[i].root % 12:
            return c.root % 12 == key.root % 12
    return False


def modal_color(chords: list[Chord], key: Key) -> str | None:
    """'mixolydian', 'dorian' or None."""
    if not chords:
        return None
    if key.mode == "major":
        mode, step = "mixolydian", 10     # bVII
    elif key.mode == "natural_minor":
        mode, step = "dorian", 5          # major IV
    else:
        return None
    modal = Key.from_name(key.root_name, mode)
    sign = [
        i for i, c in enumerate(chords)
        if c.root % 12 == (key.root + step) % 12 and c.quality in _MAJOR_FAMILY and is_diatonic(c, modal)
    ]
    if mode == "dorian":
        # A Dorian IV goes back to the tonic (Am7 D7 Am7). One that moves on
        # (E7 Em A7 D in "Isn't She Lovely", vi-II7-ii-V7-I in a major key per
        # https://www.hooktheory.com/theorytab/view/stevie-wonder/isnt-she-lovely)
        # is a secondary dominant in a key misread as minor.
        sign = [i for i in sign if _next_is_tonic(chords, i, key)]
    if len(sign) < max(_MIN_COUNT, _MIN_SHARE[mode] * len(chords)):
        return None
    outside = [c for c in chords if not is_diatonic(c, key) and not _is_minor_dominant(c, key)]
    in_mode = sum(1 for c in outside if is_diatonic(c, modal))
    if outside and in_mode / len(outside) < _MODE_SHARE:
        return None
    return mode
