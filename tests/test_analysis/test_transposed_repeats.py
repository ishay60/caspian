"""Key changes inside one section, and short sections (Notion cards, 13 Dec 2026)."""

from caspian.analysis.analyzer import analyze_song
from caspian.models.input import ChordInput, SectionInput, SongInput


def _song(*secs):
    return analyze_song(SongInput(sections=[
        SectionInput(name=n, chords=[ChordInput(symbol=s) for s in c.split()]) for n, c in secs
    ]))


LOVE_ON_TOP = [
    ("Intro", "C D/F# Am/F F/G"),
    ("Chorus 1", "C D/F# Am/F F/G C D/F# Am/F F/G C"),
    ("Chorus", "D E/G# Bm/G G/A D E/G# Bm/G G/A Eb F/A Cm/Ab Ab/Bb Eb F/A Cm/Ab Ab/Bb "
               "F G/B Dm/Bb Bb/C F G/B Dm/Bb Bb/C G A/C# Em/C C/D G A/C# Em/C C/D G"),
    ("Outro", "G A/C# Em/C C/D"),
]


def test_chorus_moving_up_reads_each_key():
    a = _song(*LOVE_ON_TOP)
    chorus = a.sections[2]
    assert [x.key.root_name for x in chorus.key_areas] == ["D", "Eb", "F", "G"]
    assert chorus.key.root_name == "D"
    numerals = [c.local_numeral or c.roman_numeral for c in chorus.chords[8:12]]
    assert numerals == ["I", "II", "vi", "IV"]


def test_outro_stays_in_last_key():
    assert _song(*LOVE_ON_TOP).sections[3].key.root_name == "G"


def test_plain_repeat_is_not_a_key_change():
    a = _song(("Verse", "C Am F G C Am F G"))
    assert not a.sections[0].key_areas


def test_short_section_keeps_key_before_it():
    a = _song(
        ("Verse", "Am Dm E7 Am Am Dm E7 Am"),
        ("Chorus", "Bbm Ebm F7 Bbm Bbm Ebm F7 Bbm Gb Ebm F7 Bbm"),
        ("Tag", "Bbm Ab"),
    )
    assert a.sections[1].key.root_name == "Bb"
    assert a.sections[2].key.root_name == "Bb"
