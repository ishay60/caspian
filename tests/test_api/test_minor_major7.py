"""Roadmap card "Minor-major chord quality" (13 Dec 2026).

Before: "CmMaj7" was dropped from the song, and Cm(maj7) read as a plain Cm,
so the line cliché C B Bb A lost its B. A minor-major seventh is the tonic
seventh chord of harmonic minor (https://en.wikipedia.org/wiki/Minor_major_seventh_chord).
"""

from fastapi.testclient import TestClient

from caspian import api


def _chords(text):
    song = TestClient(api.app).post("/api/analyze", json={"text": text}).json()
    return song, [c for s in song["sections"] for c in s["chords"]]


def test_line_cliche_keeps_its_minor_major_seventh():
    song, chords = _chords("[Verse]\nCm CmMaj7 Cm7 Cm6 Ab G7 Cm")
    assert [c["symbol"] for c in chords][:4] == ["Cm", "CmMaj7", "Cm7", "Cm6"]
    mm = chords[1]
    assert (mm["quality"], mm["roman_numeral"], mm["is_diatonic"]) == ("minor_major7", "i(maj7)", True)
    assert song["sections"][0]["line_cliches"][0]["notes"][:4] == ["C", "B", "Bb", "A"]


def test_every_spelling_reads_the_same():
    _, chords = _chords("[Verse]\nAm Am(maj7) AmM7 Am/M7 AmMaj7 Am7")
    assert [c["quality"] for c in chords[1:5]] == ["minor_major7"] * 4
    assert all(c["roman_numeral"] == "i(maj7)" for c in chords[1:5])
