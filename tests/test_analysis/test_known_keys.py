"""Real songs with known keys: the key must come out right (2026-12-02).

Live bugs: a sheet saying "key: C" / {key: G} was analysed in C/G *minor*;
יום שישי חזר (Am, 293 chords) was detected as E minor because every diatonic
chord added a point, so length swamped the tonic evidence.
"""

from pathlib import Path

import pytest

from caspian.analysis.analyzer import analyze_song
from caspian.parsing.registry import get_global_registry
from caspian.sources import tab4u, ultimate_guitar
from caspian.sources.converter import convert_raw_to_song_input

FIX = Path(__file__).parents[1] / "sources" / "fixtures"
EX = Path(__file__).parents[2] / "examples"


def _from_text(name):
    return get_global_registry().parse((EX / name).read_text(encoding="utf-8"))


def _from_tab4u(name):
    html = (FIX / "tab4u" / name).read_text(encoding="utf-8")
    return convert_raw_to_song_input(tab4u.parse_song_page(html, "https://www.tab4u.com/x"))


def _from_ug(name):
    html = (FIX / "ug" / name).read_text(encoding="utf-8")
    return convert_raw_to_song_input(ultimate_guitar.parse_tab_page(html, "https://tabs.ultimate-guitar.com/x"))


def _key(song):
    k = analyze_song(song).key
    return k.root_name, k.mode


# (song, expected key). "auto" songs have no key written on the sheet.
STATED = [
    (lambda: _from_text("let_it_be.cho"), ("C", "major")),
    (lambda: _from_text("hallelujah.chopro"), ("C", "major")),
    (lambda: _from_text("simple_chordpro.crd"), ("G", "major")),
    (lambda: _from_text("yom_shishi.txt"), ("A", "natural_minor")),
    (lambda: _from_ug("let-it-be-chords-17427.html"), ("C", "major")),
    (lambda: _from_ug("wonderwall-chords-39144.html"), ("E", "natural_minor")),
]
AUTO = [
    (lambda: _from_tab4u("71588_yom_shishi_chazar.html"), ("A", "natural_minor")),
    (lambda: _from_tab4u("1270_ani_ohev_otach.html"), ("G", "major")),
    (lambda: _from_tab4u("2760_let_it_be.html"), ("C", "major")),
    (lambda: _from_tab4u("lakachta_et_yadi.html"), ("D", "natural_minor")),  # לקחת את ידי בידך
    (lambda: _from_text("ohev_otach.txt"), ("Bb", "natural_minor")),
    (lambda: _from_text("yom_shishi.txt").model_copy(update={"key": ""}), ("A", "natural_minor")),
    (lambda: _from_text("let_it_be.cho").model_copy(update={"key": ""}), ("C", "major")),
]


@pytest.mark.parametrize("song,expected", STATED, ids=lambda x: "" if callable(x) else "-".join(x))
def test_the_key_written_on_the_sheet_is_used_with_its_mode(song, expected):
    assert _key(song()) == expected


@pytest.mark.parametrize("song,expected", AUTO, ids=lambda x: "" if callable(x) else "-".join(x))
def test_the_key_is_detected_from_the_chords(song, expected):
    assert _key(song()) == expected
