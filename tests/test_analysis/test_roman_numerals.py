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
