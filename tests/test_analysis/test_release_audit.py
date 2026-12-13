"""Music errors found in the Dec 2026 release audit of caspian.fly.dev, on real songs."""

import pytest

from caspian.analysis.analyzer import analyze_song
from caspian.models.input import ChordInput, SectionInput, SongInput


def _section(prog: str):
    song = SongInput(title="t", artist="a", key="", key_mode="", sections=[
        SectionInput(name="A", chords=[ChordInput(symbol=c) for c in prog.split()]),
    ])
    analysis = analyze_song(song)
    return analysis, analysis.sections[0].chords


def test_sus_chords_built_from_the_key_are_diatonic():
    # Hey Jude (D shapes): Asus4 = A D E. Wonderwall: Dsus4 = D G A in E minor.
    _, chords = _section("D A A7 Asus4 A D G D A7 D")
    assert next(c for c in chords if c.chord.symbol == "Asus4").is_diatonic
    _, chords = _section("Em7 G Dsus4 A7sus4 Em7 G Dsus4 A7sus4")
    assert next(c for c in chords if c.chord.symbol == "Dsus4").is_diatonic


def test_a_seventh_with_a_note_outside_the_key_is_not_diatonic():
    # Blue Bossa: Ab7 has a Gb, which is not in C minor.
    _, chords = _section("Cm7 Fm7 Dm7b5 G7 Cm7 Ebm7 Ab7 Dbmaj7 Dm7b5 G7 Cm7")
    assert not next(c for c in chords if c.chord.symbol == "Ab7").is_diatonic


@pytest.mark.parametrize("prog, symbol", [
    ("D A A7 Asus4 A D G D", "A"),    # A → A7 is the same chord with a 7th
    ("D A A7 Asus4 A D G D", "A7"),   # A7 → Asus4, same root
    ("G D Am G D C G D", "D"),        # Knockin' on Heaven's Door: V → ii is not deceptive
    ("A7 D7 A7 A7 E7 D7 A7 E7", "E7"),  # blues turnaround V7 → IV7
])
def test_not_deceptive(prog, symbol):
    _, chords = _section(prog)
    first = next(c for c in chords if c.chord.symbol == symbol)
    assert first.deceptive_resolution is None


def test_v_to_vi_is_still_deceptive():
    # Let It Be: C G Am F
    _, chords = _section("C G Am F C G F C")
    g = chords[1]
    assert g.deceptive_resolution is not None and "Am" in g.deceptive_resolution


def test_deceptive_text_spells_the_target_in_the_key():
    # F7 in Bb expects Bb, not A#.
    _, chords = _section("Bb Eb F7 Gm Eb F7 Bb")
    assert "Bb" in chords[2].deceptive_resolution


@pytest.mark.parametrize("prog, root, mode", [
    ("A7 A7 A7 A7 D7 D7 A7 A7 E7 D7 A7 E7", "A", "major"),   # 12-bar blues in A
    ("C7 F7 C7 C7 F7 F7 C7 C7 G7 F7 C7 G7", "C", "major"),   # 12-bar blues in C
])
def test_blues_key(prog, root, mode):
    analysis, _ = _section(prog)
    assert (analysis.key.root_name, analysis.key.mode) == (root, mode)


def test_blue_bossa_moves_to_d_flat():
    # "Primarily in C minor, with a simple ii V I in Db major"
    # (https://www.jazzadvice.com/jazz-standards/blue-bossa/).
    analysis, chords = _section("Cm7 Cm7 Fm7 Fm7 Dm7b5 G7 Cm7 Cm7 Ebm7 Ab7 Dbmaj7 Dbmaj7 Dm7b5 G7 Cm7 Dm7b5 G7")
    assert (analysis.key.root_name, analysis.key.mode) == ("C", "natural_minor")
    db = next(c for c in chords if c.chord.symbol == "Dbmaj7")
    assert db.local_key is not None
    assert (db.local_key.root_name, db.local_key.mode, db.local_numeral) == ("Db", "major", "Imaj7")
    assert next(c for c in chords if c.chord.symbol == "Ebm7").local_numeral == "ii7"


def test_tritone_substitution_is_not_called_borrowed():
    # The Girl from Ipanema: Fmaj7 G7 Gm7 Gb7 Fmaj7 (UG writes F#7b5).
    _, chords = _section("Fmaj7 G7 Gm7 Gb7 Fmaj7 Gb7 Fmaj7")
    gb7 = chords[3]
    types = [i.type for i in gb7.interpretations]
    assert "tritone_substitution" in types and "borrowed" not in types
    assert "C7" in gb7.interpretations[0].detail
