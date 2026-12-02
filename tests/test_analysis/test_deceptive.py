"""Tests for deceptive resolution detection."""

import pytest
from caspian.analysis.deceptive import detect_deceptive_resolution
from caspian.models.key import Key
from caspian.parsing.chord_parser import parse_chord


class TestDeceptiveResolution:
    def test_e_to_dm_in_am(self):
        """E → Dm in Am: E is V, expected Am, got Dm = deceptive."""
        key = Key.from_name("A", "natural_minor")
        chord = parse_chord("E")
        next_chord = parse_chord("Dm")
        result = detect_deceptive_resolution(chord, next_chord, key)
        assert result is not None
        assert "Deceptive" in result
        assert "Dm" in result

    def test_e_to_am_not_deceptive(self):
        """E → Am: normal V → i resolution."""
        key = Key.from_name("A", "natural_minor")
        chord = parse_chord("E")
        next_chord = parse_chord("Am")
        result = detect_deceptive_resolution(chord, next_chord, key)
        assert result is None

    def test_g7_to_c_in_c_major_not_deceptive(self):
        """G7 → C: normal V7 → I resolution."""
        key = Key.from_name("C", "major")
        chord = parse_chord("G7")
        next_chord = parse_chord("C")
        result = detect_deceptive_resolution(chord, next_chord, key)
        assert result is None

    def test_g7_to_am_in_c_major(self):
        """G7 → Am in C: deceptive V7 → vi."""
        key = Key.from_name("C", "major")
        chord = parse_chord("G7")
        next_chord = parse_chord("Am")
        result = detect_deceptive_resolution(chord, next_chord, key)
        assert result is not None
        assert "Deceptive" in result

    def test_minor_chord_not_deceptive(self):
        """Dm → G in C: Dm is not a dominant, so no deceptive detection."""
        key = Key.from_name("C", "major")
        chord = parse_chord("Dm")
        next_chord = parse_chord("G")
        result = detect_deceptive_resolution(chord, next_chord, key)
        assert result is None

    def test_no_next_chord(self):
        """No next chord → no deceptive resolution."""
        key = Key.from_name("A", "natural_minor")
        chord = parse_chord("E")
        result = detect_deceptive_resolution(chord, None, key)
        assert result is None


def _dec(symbol, next_symbol, key_root, mode):
    return detect_deceptive_resolution(parse_chord(symbol), parse_chord(next_symbol), Key.from_name(key_root, mode))


class TestOnlyRealDominantsAreDeceptive:
    """Live bug (2026-12-02): יום שישי חזר showed 'Deceptive 95' because every
    major chord a 5th above a scale note was treated as a dominant."""

    @pytest.mark.parametrize("chord,nxt,root,mode", [
        ("C", "G", "C", "major"),               # I is not a dominant
        ("F", "C", "C", "major"),               # IV is not a dominant
        ("D", "Am", "A", "natural_minor"),      # Dorian IV in minor
        ("C", "Am", "A", "natural_minor"),      # III in minor
        ("D", "D", "A", "natural_minor"),       # repeated chord, nothing resolved yet
        ("A", "Dm", "C", "major"),              # chromatic triad that does resolve (V/ii)
    ])
    def test_not_deceptive(self, chord, nxt, root, mode):
        assert _dec(chord, nxt, root, mode) is None

    @pytest.mark.parametrize("chord,nxt,root,mode", [
        ("E", "Dm", "A", "natural_minor"),      # V → iv (the song's real one)
        ("G7", "Am", "C", "major"),             # V7 → vi
        ("D7", "Em", "C", "major"),             # V7/V → iii
    ])
    def test_still_deceptive(self, chord, nxt, root, mode):
        assert _dec(chord, nxt, root, mode) is not None


def test_whole_song_only_flags_real_deceptive_cadences():
    from pathlib import Path
    from fastapi.testclient import TestClient
    from caspian.api import app
    text = (Path(__file__).parents[2] / "examples" / "yom_shishi.txt").read_text()
    d = TestClient(app).post("/api/analyze", json={"text": text}).json()
    flagged = {c["symbol"] for s in d["sections"] for c in s["chords"] if c["deceptive_resolution"]}
    assert flagged <= {"E", "E7"}, flagged
