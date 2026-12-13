"""Tests for pattern detection."""

from caspian.analysis.patterns import detect_repeated_progressions, detect_pedal_points
from caspian.parsing.chord_parser import parse_chord


class TestRepeatedProgressions:
    def test_repeated_pair(self):
        chords = [parse_chord(s) for s in ["Am", "D", "Am", "D"]]
        patterns = detect_repeated_progressions(chords)
        assert len(patterns) >= 1
        assert any("Am → D" in p.detail for p in patterns)

    def test_no_repeat(self):
        chords = [parse_chord(s) for s in ["Am", "Dm", "E", "F"]]
        patterns = detect_repeated_progressions(chords)
        assert len(patterns) == 0


class TestPedalPoints:
    def test_pedal_on_e(self):
        """Am/E, E, E7 over one bass E -> a pedal on E."""
        chords = [parse_chord(s) for s in ["Am/E", "E", "E7", "Dm"]]
        patterns = detect_pedal_points(chords)
        assert len(patterns) == 1
        assert "E" in patterns[0].detail

    def test_one_chord_repeated_is_not_a_pedal(self):
        # יושב על הגדר: three bars of Bbm were called "a pedal on A#" (13 Dec 2026).
        chords = [parse_chord(s) for s in ["Bbm", "Bbm", "Bbm", "Gb"]]
        assert detect_pedal_points(chords) == []

    def test_no_pedal(self):
        chords = [parse_chord(s) for s in ["Am", "Dm", "E", "F"]]
        patterns = detect_pedal_points(chords)
        assert len(patterns) == 0
