"""Mixolydian / Dorian feel inside a major / minor key.

Norwegian Wood and Sweet Home Alabama are listed as Mixolydian at
https://en.wikipedia.org/wiki/Mixolydian_mode; Isn't She Lovely is in E major
(https://www.hooktheory.com/theorytab/view/stevie-wonder/isnt-she-lovely).
"""

import pytest

from caspian.analysis.analyzer import analyze_song
from caspian.models.input import SectionInput, SongInput


def color(key, mode, chords):
    song = SongInput(key=key, key_mode=mode, sections=[
        SectionInput(name="A", chords=[{"symbol": c} for c in chords.split()])])
    return analyze_song(song).modal_color


@pytest.mark.parametrize("key, mode, chords, expected", [
    ("D", "major", "D C G D D C G D D C G D Dm G G Dm Em A D C G D", "mixolydian"),   # Norwegian Wood
    ("D", "major", "D C G D C G D C G D C G F C D C G D C G", "mixolydian"),           # Sweet Home Alabama
    ("A", "natural_minor", "Am7 D7 Am7 D7 Am7 D7 Am7 D7", "dorian"),                   # Oye Como Va
    ("C", "major", "C G Am F C G F C Dm C C G Am F C G F C", None),                    # Let It Be
    ("A", "major", "A7 D7 A7 A7 D7 D7 A7 A7 E7 D7 A7 E7", None),                       # a blues
    ("B", "major", "B A G B B A G B A G B B A G B", None),                              # bVII and bVI equally
    ("B", "natural_minor", "Bm7 E E7 Em A7 D Bm7 E E7 Em A7 D", None),                 # Isn't She Lovely in D
    ("C", "major", "C Bm7 E7 Am G F G C C/B Am D7 F C", None),                         # Yesterday
])
def test_modal_color(key, mode, chords, expected):
    assert color(key, mode, chords) == expected
