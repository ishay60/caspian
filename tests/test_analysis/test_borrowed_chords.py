"""Tests for borrowed chord detection."""

import pytest
from caspian.analysis.borrowed_chords import detect_borrowed_chord
from caspian.models.key import Key
from caspian.parsing.chord_parser import parse_chord


class TestBorrowedChords:
    def test_d_major_in_am_borrowed_from_dorian(self):
        """D major in Am = borrowed from A Dorian (IV instead of iv)."""
        key = Key.from_name("A", "natural_minor")
        chord = parse_chord("D")
        sources = detect_borrowed_chord(chord, key)
        assert "Dorian" in sources

    def test_am_is_not_borrowed(self):
        """Am in Am = diatonic, not borrowed."""
        key = Key.from_name("A", "natural_minor")
        chord = parse_chord("Am")
        sources = detect_borrowed_chord(chord, key)
        assert sources == []

    def test_f_is_not_borrowed(self):
        """F major in Am = diatonic (bVI), not borrowed."""
        key = Key.from_name("A", "natural_minor")
        chord = parse_chord("F")
        sources = detect_borrowed_chord(chord, key)
        assert sources == []

    def test_e_major_borrowed_from_harmonic_minor(self):
        """E major in Am natural minor is borrowed from harmonic minor."""
        key = Key.from_name("A", "natural_minor")
        chord = parse_chord("E")
        sources = detect_borrowed_chord(chord, key)
        assert "Harmonic Minor" in sources


class TestLikeliestSourceFirst:
    """Borrowed chords list the likeliest parallel mode first."""

    @pytest.mark.parametrize("key_name,mode,symbol,first", [
        # Minor keys: Dorian IV, Picardy third, raised 7th of harmonic minor
        ("A", "natural_minor", "D", "Dorian"),
        ("A", "natural_minor", "Bm", "Dorian"),
        ("A", "natural_minor", "A", "Major"),
        ("A", "natural_minor", "E", "Harmonic Minor"),
        ("A", "natural_minor", "G#dim", "Harmonic Minor"),
        ("A", "natural_minor", "Bb", "Phrygian"),
        # Major keys: parallel minor first
        ("C", "major", "Fm", "Natural Minor"),
        ("C", "major", "Ab", "Natural Minor"),
        ("C", "major", "Eb", "Natural Minor"),
        ("C", "major", "Bb", "Mixolydian"),
        ("C", "major", "Db", "Phrygian"),
    ])
    def test_first_source(self, key_name, mode, symbol, first):
        key = Key.from_name(key_name, mode)
        sources = detect_borrowed_chord(parse_chord(symbol), key)
        assert sources[0] == first

    def test_bvii_in_major_lists_mixolydian_then_natural_minor(self):
        key = Key.from_name("C", "major")
        assert detect_borrowed_chord(parse_chord("Bb"), key)[:2] == [
            "Mixolydian", "Natural Minor",
        ]

    def test_d_in_am_full_order(self):
        key = Key.from_name("A", "natural_minor")
        assert detect_borrowed_chord(parse_chord("D"), key) == [
            "Dorian", "Major", "Melodic Minor", "Mixolydian",
        ]

    def test_unlisted_home_mode_falls_back_to_closest(self):
        # A Dorian home: Am(b6)... F major needs F natural, so Natural Minor
        # (1 note changed) beats Phrygian (2).
        key = Key.from_name("A", "dorian")
        sources = detect_borrowed_chord(parse_chord("F"), key)
        assert sources[0] == "Natural Minor"


def test_analyzer_gives_alternatives_lower_confidence():
    from caspian.analysis.analyzer import _analyze_chord

    key = Key.from_name("A", "natural_minor")
    ca = _analyze_chord(parse_chord("D"), None, None, key)
    borrowed = [i for i in ca.interpretations if i.type == "borrowed"]
    assert borrowed[0].detail == "Borrowed from A Dorian"
    assert borrowed[0].confidence == 0.95
    assert all(b.confidence < 0.95 for b in borrowed[1:])
    assert ca.diatonic_in_scales[0] == "dorian"
