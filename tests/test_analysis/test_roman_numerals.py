"""Tests for Roman numeral assignment."""

import pytest
from caspian.analysis.roman_numerals import assign_roman_numeral
from caspian.models.key import Key
from caspian.parsing.chord_parser import parse_chord


class TestRomanNumeralsAmNaturalMinor:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.key = Key.from_name("A", "natural_minor")

    @pytest.mark.parametrize("symbol,expected", [
        ("Am", "i"),
        ("C", "III"),
        ("Dm", "iv"),
        ("Em", "v"),
        ("F", "VI"),
        ("G", "VII"),
        ("E", "V"),         # E major — root is degree 5, major = uppercase
        ("E7", "V7"),
        ("D", "IV"),        # D major in Am: D is degree 4, uppercase = major (non-diatonic quality)
        ("Am/E", "i"),      # Slash chord keeps root's numeral
    ])
    def test_numeral(self, symbol, expected):
        chord = parse_chord(symbol)
        result = assign_roman_numeral(chord, self.key)
        assert result == expected


class TestRomanNumeralsCMajor:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.key = Key.from_name("C", "major")

    @pytest.mark.parametrize("symbol,expected", [
        ("C", "I"),
        ("Dm", "ii"),
        ("Em", "iii"),
        ("F", "IV"),
        ("G", "V"),
        ("Am", "vi"),
        ("G7", "V7"),
    ])
    def test_numeral(self, symbol, expected):
        chord = parse_chord(symbol)
        result = assign_roman_numeral(chord, self.key)
        assert result == expected


def test_tritone_numeral_follows_written_letter():
    """Bb in E minor is a lowered fifth (bV); A# is a raised fourth (#IV).

    Lydian's raised fourth is #iv° and Locrian's lowered fifth is bV
    (https://en.wikipedia.org/wiki/Roman_numeral_analysis, mode tables).
    """
    from caspian.analysis.roman_numerals import assign_roman_numeral
    from caspian.models.key import Key
    from caspian.parsing.chord_parser import parse_chord

    e_minor = Key.from_name("E", "natural_minor")
    assert assign_roman_numeral(parse_chord("Bb"), e_minor) == "bV"
    assert assign_roman_numeral(parse_chord("Bb7"), e_minor) == "bV7"
    assert assign_roman_numeral(parse_chord("A#"), e_minor) == "#IV"
    c_major = Key.from_name("C", "major")
    assert assign_roman_numeral(parse_chord("F#"), c_major) == "#IV"
    assert assign_roman_numeral(parse_chord("Gb"), c_major) == "bV"
    # Other chromatic roots keep their one standard name.
    assert assign_roman_numeral(parse_chord("D#"), c_major) == "bIII"
    assert assign_roman_numeral(parse_chord("Db"), e_minor) == "#VI"
    # Leading-tone diminished chords stay sharp.
    assert assign_roman_numeral(parse_chord("Gbdim7"), c_major) == "#iv°7"


def test_power_chords_have_no_third():
    """E5 is root and fifth only (https://en.wikipedia.org/wiki/Power_chord).

    Read as an E major triad, a riff like Iron Man's (B5 D5 E5 G5) came out
    in a major key; without the third the other chords decide the mode.
    """
    from caspian.analysis.key_detector import _auto_detect_key
    from caspian.analysis.roman_numerals import assign_roman_numeral
    from caspian.models.key import Key
    from caspian.parsing.chord_parser import parse_chord

    e5 = parse_chord("E5")
    assert e5.pitches == (4, 11) and e5.is_power
    riff = [parse_chord(c) for c in "B5 D5 E5 G5 D5 E5 B5 D5 E5 G5 D5 E5".split()]
    key = _auto_detect_key(riff)
    assert (key.root_name, key.mode) == ("E", "natural_minor")
    em = Key.from_name("E", "natural_minor")
    assert [assign_roman_numeral(parse_chord(c), em) for c in ("E5", "G5", "D5", "B5", "A5")] == [
        "i5", "III5", "VII5", "V5", "iv5"]
    assert assign_roman_numeral(parse_chord("E5"), Key.from_name("E", "major")) == "I5"
    # Power chords on a major key's notes keep it major.
    song = [parse_chord(c) for c in "E5 A5 B5 E5 A5 B5 C#m E5".split()]
    assert _auto_detect_key(song).mode == "major"


def test_sus_chords_keep_sus_in_the_numeral():
    # Hooktheory writes Livin' on a Prayer's Esus4 in E minor as isus4.
    from caspian.analysis.roman_numerals import assign_roman_numeral
    from caspian.models.key import Key
    from caspian.parsing.chord_parser import parse_chord
    assert assign_roman_numeral(parse_chord("Esus4"), Key.from_name("E", "natural_minor")) == "isus4"
    assert assign_roman_numeral(parse_chord("Asus4"), Key.from_name("D", "major")) == "Vsus4"
    assert assign_roman_numeral(parse_chord("Dsus2"), Key.from_name("C", "major")) == "iisus2"
