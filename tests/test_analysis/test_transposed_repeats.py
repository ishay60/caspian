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


def test_short_sequence_is_not_a_key_change():
    # Life On Mars? pre-chorus: a four-chord sequence moved up a fourth once.
    a = _song(("Pre-Chorus", "Ab Eaug Fm Ab7 Db Aaug Bbm Db7"))
    assert not a.sections[0].key_areas


GIANT_STEPS_UG = (
    "Bmaj7 D7 Gmaj7 Bb7 Ebmaj7 Am7 D7 Gmaj7 Bb7 Ebmaj7 F#7 Bmaj7 Fm7 Bb7 Ebmaj7 Am7 D7 "
    "Gmaj7 C#m7 F#7 Bmaj7 Fm7 Bb7 Ebmaj7 C#m7 F#7 D13 Gmaj7 Bb13 Am9 D9 Bb13 Ebmaj7 Fb13 "
    "Ebmaj7 Bb9 Am9 D9 C#m9 F#13 Fm9 Bb13 C#11 F#9"
)


def test_giant_steps_turnaround_points_to_b():
    # C#m7 F#7 before D13 (the next chorus) is the ii–V back to B, not bvii7–bIII7 in Eb.
    sec = _song(("Tab", GIANT_STEPS_UG)).sections[0]
    for i in (24, 25, 38, 39):
        assert sec.chords[i].local_key is None or sec.chords[i].local_key.root_name == "B", i
        assert (sec.chords[i].local_numeral or sec.chords[i].roman_numeral) in ("ii7", "V7"), i


HALLELUJAH_TAB4U = (
    "Ab/Eb Ab Ab/Eb Ab Ab/Eb Ab Ab/Eb Ab Ab/Eb Cm7 Fm7 Ebm7 Ab7 Db Gb7 Ab Ab/G Fm7 Bbm7 Eb7 Ab "
    "Ab/Eb Ab Ab/Eb Ab Ab/Eb Ab Ab/Eb Cm7 Fm7 Bbm7 Eb7 Db Ddim Ab/Eb Edim Fm7 Bbm7 Eb7 Ab E7 A "
    "A/E A A/E A A/E A A/E C#m7 F#m7 Em7 A7 D G7 A A/G# F#m7 Bm7 E7 A A/E A A/E A A/E A A/E C#m7 "
    "F#m7 Bm7 E7 D D#dim A/E Fdim F#m7 Bm7 E7 A F7 Bb Bb/F Bb Bb/F Bb Bb/F Bb Bb/F Dm7 Gm7 Fm7 Bb7 "
    "Eb Edim Bb/F Gbdim Gm7 Cm7 F7 Bb F#7 B B/F# B B/F# B B/F# B B/F# D#m7 G#m7 F#m7 B7 E Fdim "
    "B/F# Gdim G#m7 C#m F#7 B B7 E Fdim B/F# Gdim G#m7 C#m7 F#7 B"
)


def test_hallelujah_moves_up_a_half_step_per_verse():
    # Tab4u's Hallelujah (Gali Atari) is one 131-chord section: Ab, A, Bb, B.
    sec = _song(("Intro", "Ab Ab/Eb Ab Ab/Eb Ab Ab/Eb Ab"), ("", HALLELUJAH_TAB4U)).sections[1]
    assert [(a.key.root_name, a.key.mode, a.start) for a in sec.key_areas] == [
        ("Ab", "major", 0), ("A", "major", 40), ("Bb", "major", 80), ("B", "major", 101)]
    # Bbm7 Eb7 → Ab is ii–V–I in Ab, not a stay in Bb minor.
    assert all(c.local_key is None for c in sec.chords[:40])
