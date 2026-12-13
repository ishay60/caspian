"""A tab page's stated tuning applies to staves without string names (Notion card, 13 Dec 2026)."""

from caspian.parsing.tab_reader import find_staves, tuning_from_names, STANDARD_GUITAR
from caspian.sources.ultimate_guitar import _tuning

UNLABELLED = "\n".join([
    "|-----------------|",
    "|-----------------|",
    "|-----------------|",
    "|-----------------|",
    "|-----------------|",
    "|-0---------------|",
])


def test_drop_d_names():
    assert tuning_from_names("D A D G B E".split()) == (64, 59, 55, 50, 45, 38)


def test_half_step_down():
    assert tuning_from_names("Eb Ab Db Gb Bb Eb".split()) == tuple(p - 1 for p in reversed(STANDARD_GUITAR))


def test_unlabelled_staff_uses_page_tuning():
    staff = find_staves(UNLABELLED, tuning_from_names("D A D G B E".split()))[0]
    assert staff.events[0].notes[0].midi == 38   # open low string is D2, not E2


def test_unlabelled_staff_standard_without_tuning():
    assert find_staves(UNLABELLED)[0].events[0].notes[0].midi == 40


def test_labelled_staff_keeps_its_labels():
    labelled = "\n".join(f"{n}|-----|" for n in "eBGDA") + "\nE|-0---|"
    staff = find_staves(labelled, tuning_from_names("D A D G B E".split()))[0]
    assert staff.events[0].notes[0].midi == 40


def test_ug_meta_tuning():
    # As on a live UG tab page, 13 Dec 2026.
    assert _tuning({"tuning": {"name": "Standard", "value": "E A D G B E", "index": 1}}) is None
    assert _tuning({"tuning": {"name": "Drop D", "value": "D A D G B E"}}) == ["D", "A", "D", "G", "B", "E"]
    assert _tuning({}) is None
    assert _tuning({"tuning": {"value": "nonsense"}}) is None


# UG's Lynyrd Skynyrd "Free Bird" solo tab 73841 (13 Dec 2026): no string
# names and no opening bar. It used to open as "only the words".
NO_NAMES = """\
-15--------15----------------------------|---------------18-----18------------|
----15-18b----18b-18b-18-15-18-18b-15-18b|-18-15-18b-18b----18b----18b-18b----|
-----------------------------------------|------------------------------------|
-----------------------------------------|------------------------------------|
-----------------------------------------|------------------------------------|
-----------------------------------------|------------------------------------|
"""


def test_staff_without_names_or_opening_bar():
    staves = find_staves(NO_NAMES)
    assert len(staves) == 1
    first = staves[0].events[0].notes[0]
    assert (first.string, first.fret, first.midi) == (1, 15, 79)   # high E + 15 = G5


def test_a_dash_rule_is_not_a_staff():
    from caspian.parsing.tab_reader import is_staff_line
    assert not is_staff_line("--------------------------------------")
    assert not is_staff_line("---- Chorus ----")
