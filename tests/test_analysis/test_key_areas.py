"""Sections that move through keys: Giant Steps and the Coltrane cycle.

Changes from https://en.wikipedia.org/wiki/Coltrane_changes; the 16-bar form,
the three key centres B, G and Eb, and their order (down a major third each
bar in the first two lines, up one every two bars in the third) from
https://www.everythingjazz.com/story/circle-of-fifths-the-harmony-of-john-coltranes-giant-steps-explained/
"""

from caspian.analysis.analyzer import analyze_song
from caspian.parsing.chord_parser import parse_chord
from caspian.parsing.input_parser import parse_song
from caspian.models.chord import ChordQuality

GIANT_STEPS = """| BMaj7 D7 | GMaj7 Bb7 | EbMaj7 | Am7 D7 |
| GMaj7 Bb7 | EbMaj7 F#7 | BMaj7 | Fm7 Bb7 |
| EbMaj7 | Am7 D7 | GMaj7 | C#m7 F#7 |
| BMaj7 | Fm7 Bb7 | EbMaj7 | C#m7 F#7 |"""


def _section(text):
    analysis = analyze_song(parse_song(text))
    assert len(analysis.sections) == 1
    return analysis.sections[0]


def test_giant_steps_names_the_major_third_cycle():
    cycle = _section(GIANT_STEPS).key_cycle
    assert cycle is not None
    assert cycle.interval == "major_third"
    assert cycle.keys == ["B", "G", "Eb"]
    # Bars 1-3: B, G, Eb, each a major third below the one before.
    assert cycle.moves[:2] == ["down", "down"]


def test_giant_steps_third_line_climbs():
    # Bars 9-13: Eb, G, B: up a major third every two bars.
    areas = _section(GIANT_STEPS).key_areas
    keys = [a.key.root_name for a in areas]
    assert keys == ["B", "G", "Eb", "G", "Eb", "B", "Eb", "G", "B", "Eb", "B"]


def test_each_dominant_is_v7_of_the_next_key():
    chords = _section(GIANT_STEPS).chords
    by_symbol = {}
    for ca in chords:
        by_symbol.setdefault(ca.chord.symbol, ca)
    d7 = by_symbol["D7"]
    assert d7.local_key.root_name == "G" and d7.local_numeral == "V7"
    assert d7.harmonic_function == "dominant"
    assert not any(i.type == "borrowed" for i in d7.interpretations)
    bb7 = by_symbol["Bb7"]
    assert bb7.local_key.root_name == "Eb" and bb7.local_numeral == "V7"
    assert bb7.secondary_dominant is None
    am7 = by_symbol["Am7"]
    assert am7.local_numeral == "ii7"
    assert am7.interpretations[0].detail == "ii7 in G major (ii–V–I)"


def test_giant_steps_cadences_in_each_key():
    details = [c.detail for c in _section(GIANT_STEPS).cadences]
    assert "D7 → GMaj7: V7–I in G" in details
    assert "Bb7 → EbMaj7: V7–I in Eb" in details
    assert "F#7 → BMaj7: V7–I" in details


def test_one_key_song_with_secondary_dominants_stays_in_its_key():
    # A7 → Dm and E7 → Am tonicize chords that are already in C.
    section = _section("| C | A7 | Dm | G7 |\n| C | E7 | Am | G7 |")
    assert section.key_areas == []
    assert section.key_cycle is None
    assert all(ca.local_key is None for ca in section.chords)


def test_lead_sheet_chord_spellings():
    # https://en.wikipedia.org/wiki/Chord_names_and_symbols_(popular_music)
    assert parse_chord("BMaj7").quality == ChordQuality.MAJOR7
    assert parse_chord("CMa7").quality == ChordQuality.MAJOR7
    assert parse_chord("CΔ7").quality == ChordQuality.MAJOR7
    assert parse_chord("CΔ").quality == ChordQuality.MAJOR7
    assert parse_chord("C−7").quality == ChordQuality.MINOR7
    assert parse_chord("C-7").quality == ChordQuality.MINOR7
    assert parse_chord("C−").quality == ChordQuality.MINOR
    assert parse_chord("Fm7").quality == ChordQuality.MINOR7


def test_major_seventh_on_a_scale_degree_is_diatonic():
    # The diatonic sevenths of a major key: Imaj7, ii7, iii7, IVmaj7, V7, vi7, viiø7
    # (https://milnepublishing.geneseo.edu/fundamentals-function-form/chapter/18-seventh-chords/).
    from caspian.models.key import Key
    from caspian.theory.scales import is_diatonic
    c = Key.from_name("C", "major")
    for sym in ["Cmaj7", "Dm7", "Em7", "Fmaj7", "G7", "Am7", "Bm7b5"]:
        assert is_diatonic(parse_chord(sym), c), sym
    assert not is_diatonic(parse_chord("Gmaj7"), c)  # F# is not in C
    assert is_diatonic(parse_chord("Bmaj7"), Key.from_name("B", "major"))
