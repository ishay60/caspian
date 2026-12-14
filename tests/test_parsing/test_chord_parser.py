"""Tests for chord parser — Sprint 1 core tests."""

import pytest
from caspian.parsing.chord_parser import parse_chord
from caspian.models.chord import ChordQuality


@pytest.mark.parametrize("symbol,root_name,root_pitch,quality,bass_name,bass_pitch", [
    ("Am", "A", 9, ChordQuality.MINOR, "A", 9),
    ("Am/E", "A", 9, ChordQuality.MINOR, "E", 4),
    ("D#dim", "D#", 3, ChordQuality.DIMINISHED, "D#", 3),
    ("Bm7b5", "B", 11, ChordQuality.HALF_DIMINISHED, "B", 11),
    ("Fmaj7", "F", 5, ChordQuality.MAJOR7, "F", 5),
    ("A/C#", "A", 9, ChordQuality.MAJOR, "C#", 1),
    ("E7", "E", 4, ChordQuality.DOMINANT7, "E", 4),
    ("Gsus4", "G", 7, ChordQuality.SUSPENDED4, "G", 7),
    ("C", "C", 0, ChordQuality.MAJOR, "C", 0),
    ("Dm", "D", 2, ChordQuality.MINOR, "D", 2),
    ("F", "F", 5, ChordQuality.MAJOR, "F", 5),
    ("B", "B", 11, ChordQuality.MAJOR, "B", 11),
    ("Em", "E", 4, ChordQuality.MINOR, "E", 4),
    ("F#dim", "F#", 6, ChordQuality.DIMINISHED, "F#", 6),
    ("Am/C", "A", 9, ChordQuality.MINOR, "C", 0),
    ("Cm7", "C", 0, ChordQuality.MINOR7, "C", 0),
    ("G7", "G", 7, ChordQuality.DOMINANT7, "G", 7),
    ("A7", "A", 9, ChordQuality.DOMINANT7, "A", 9),
    ("Eaug", "E", 4, ChordQuality.AUGMENTED, "E", 4),
    ("C+", "C", 0, ChordQuality.AUGMENTED, "C", 0),
    ("A6", "A", 9, ChordQuality.MAJOR6, "A", 9),
    ("Bbm", "Bb", 10, ChordQuality.MINOR, "Bb", 10),
    ("Ebdim", "Eb", 3, ChordQuality.DIMINISHED, "Eb", 3),
    ("GM7", "G", 7, ChordQuality.MAJOR7, "G", 7),
    ("Gsus2", "G", 7, ChordQuality.SUSPENDED2, "G", 7),
])
def test_parse_chord(symbol, root_name, root_pitch, quality, bass_name, bass_pitch):
    chord = parse_chord(symbol)
    assert chord.root_name == root_name
    assert chord.root == root_pitch
    assert chord.quality == quality
    assert chord.bass_name == bass_name
    assert chord.bass == bass_pitch


def test_tab4u_sus7_normalization():
    """tab4u writes Bsus7 meaning B7sus4."""
    chord = parse_chord("Bsus7")
    assert chord.quality == ChordQuality.DOMINANT7SUS4
    assert chord.root_name == "B"
    assert chord.root == 11


def test_chord_pitches_am():
    chord = parse_chord("Am")
    # A=9, C=0, E=4 → sorted: (0, 4, 9)
    assert set(chord.pitches) == {9, 0, 4}


def test_chord_pitches_d_sharp_dim():
    chord = parse_chord("D#dim")
    # D#=3, F#=6, A=9 → sorted: (3, 6, 9)
    assert set(chord.pitches) == {3, 6, 9}


def test_chord_is_inverted():
    assert parse_chord("Am/E").is_inverted is True
    assert parse_chord("Am").is_inverted is False


def test_chord_symbol_preserved():
    chord = parse_chord("Am/E")
    assert chord.symbol == "Am/E"


def test_dm7_slash_9_parsed_as_dm7():
    """Dm7/9 (extension, not bass) parses as Dm7, symbol preserved."""
    chord = parse_chord("Dm7/9")
    assert chord.symbol == "Dm7/9"
    assert chord.root_name == "D"
    assert chord.quality.value == "minor7"
    assert chord.bass_name == "D"


def test_empty_chord_raises():
    with pytest.raises(ValueError):
        parse_chord("")


def test_invalid_chord_raises():
    with pytest.raises(ValueError):
        parse_chord("XYZ")


@pytest.mark.parametrize("symbol,quality", [
    ("Am7(b9)", ChordQuality.MINOR7),
    ("E7(#9,b13)", ChordQuality.DOMINANT7),
    ("C9", ChordQuality.DOMINANT7),
    ("Am9", ChordQuality.MINOR7),
    ("Cmaj9", ChordQuality.MAJOR7),
    ("Cadd9", ChordQuality.MAJOR),
    ("A7b9", ChordQuality.DOMINANT7),
    ("Csus", ChordQuality.SUSPENDED4),
])
def test_extensions_keep_base_quality(symbol, quality):
    assert parse_chord(symbol).quality == quality


@pytest.mark.parametrize("symbol", ["Be", "Do", "Gx", "Cadd"])
def test_unknown_suffix_rejected(symbol):
    with pytest.raises(ValueError):
        parse_chord(symbol)


# Roadmap card "Minor-major chord quality" (13 Dec 2026): Cm(maj7) read as plain
# Cm, and "CmMaj7" was dropped from the song. A minor-major seventh is a minor
# triad with a major seventh, {0, 3, 7, 11}
# (https://en.wikipedia.org/wiki/Minor_major_seventh_chord).
@pytest.mark.parametrize("symbol", [
    "Cm(maj7)", "CmMaj7", "CmM7", "Cmmaj7", "Cm/M7", "Cminmaj7", "C−Δ7", "C-Δ7", "CmΔ7", "Cm(Maj7)",
])
def test_minor_major_seventh_spellings(symbol):
    c = parse_chord(symbol)
    assert c.quality == ChordQuality.MINOR_MAJOR7
    assert c.pitches == (0, 3, 7, 11)
    assert c.bass_name == "C"


def test_minor_major_seventh_keeps_extensions_and_bass():
    assert parse_chord("Am(maj9)").pitches == (0, 4, 8, 9)  # A C E G#
    c = parse_chord("AmM7/E")
    assert (c.quality, c.bass_name) == (ChordQuality.MINOR_MAJOR7, "E")


@pytest.mark.parametrize("symbol,quality,bass", [
    ("D7M/F#", ChordQuality.MAJOR7, "F#"),
    ("F#7M", ChordQuality.MAJOR7, "F#"),
    ("Cm7M", ChordQuality.MINOR_MAJOR7, "C"),
    ("Fo", ChordQuality.DIMINISHED7, "F"),
    ("Cº", ChordQuality.DIMINISHED7, "C"),
    ("F#m7/5b", ChordQuality.HALF_DIMINISHED, "F#"),
    ("G#m7/5-", ChordQuality.HALF_DIMINISHED, "G#"),
    ("B7/9b", ChordQuality.DOMINANT7, "B"),
    ("F7/5+", ChordQuality.DOMINANT7, "F"),
    ("A6/7", ChordQuality.DOMINANT7, "A"),
    ("D6/9", ChordQuality.MAJOR6, "D"),
    ("Eb7M/G", ChordQuality.MAJOR7, "G"),
])
def test_brazilian_chord_symbols(symbol, quality, bass):
    """Cifras on old UG Jobim sheets (Desafinado): 7M, º, tensions after a slash.

    https://revistas.ufg.br/musica/article/download/23528/13813
    """
    chord = parse_chord(symbol)
    assert chord.quality == quality
    assert chord.bass_name == bass


def test_tension_after_slash_is_not_shown_as_a_bass_note():
    """D6/9 was shown as "D6/D": the 9 after the slash was respelled as the bass."""
    from caspian.analysis.analyzer import analyze_song
    from caspian.api import _serialize_chord
    from caspian.models.input import SongInput

    song = SongInput(title="t", key="D", sections=[
        {"name": "v", "chords": [{"symbol": c} for c in ["D6/9", "Em7/9", "A7", "D/F#"]]}])
    a = analyze_song(song)
    shown = [_serialize_chord(ca, a.key).symbol for ca in a.sections[0].chords]
    assert shown == ["D6/9", "Em7/9", "A7", "D/F#"]
def test_bare_4_after_root_is_sus4():
    # Tab4u writes Esus4 as "E4" (its diagram 0-2-2-2-0-0 is E A B).
    from caspian.models.chord import ChordQuality
    for sym, pcs in (("E4", {4, 9, 11}), ("A4/C#", {9, 2, 4})):
        c = parse_chord(sym)
        assert c.quality == ChordQuality.SUSPENDED4
        assert set(c.pitches) == pcs
