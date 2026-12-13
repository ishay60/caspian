"""V → vi inside a repeating pop loop is not a deceptive cadence (Notion card, 13 Dec 2026)."""

from caspian.analysis.analyzer import analyze_song
from caspian.analysis.loops import find_loop
from caspian.parsing.registry import get_global_registry


def _deceptives(text):
    song = analyze_song(get_global_registry().parse(text))
    return [ca.chord.symbol for s in song.sections for ca in s.chords if ca.deceptive_resolution]


def _loop_notes(text):
    song = analyze_song(get_global_registry().parse(text))
    return [it.detail for s in song.sections for ca in s.chords for it in ca.interpretations if it.type == "loop"]


def test_axis_loop_not_deceptive():
    text = "C G Am F\nC G Am F\nC G Am F\nC G Am F"
    assert _deceptives(text) == []
    assert _loop_notes(text)[0] == "G → Am is part of the repeating loop C G Am F, not a deceptive cadence"


def test_no_woman_no_cry_loop():
    assert _deceptives("C G Am F C F C G\nC G Am F C F C G") == []


def test_loop_ending_on_vi_flagged_once():
    # IV–I–V–vi ends on V–vi: Open Music Theory calls that a deceptive cadence.
    assert _deceptives("key: C\nverse:\nF C G Am\nF C G Am\nF C G Am") == ["G"]


def test_one_off_v_vi_still_deceptive():
    assert _deceptives("C F G Am\nF G C") == ["G"]


def test_find_loop():
    s = "C G Am F C G Am F".split()
    assert find_loop(s, 1) == (0, 4)
    assert find_loop("C F G Am F G C".split(), 2) is None
