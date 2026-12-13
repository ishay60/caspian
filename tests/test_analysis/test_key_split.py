"""A long unmarked section is split where the key changes (pasted sheets).

The fixture keeps the layout and chords of a Nagnu word-per-line copy of a
song that goes from A minor up a half step to Bb minor, with made-up words;
its opening line comes back on Bbm.
"""

from pathlib import Path

from fastapi.testclient import TestClient

from caspian.analysis.analyzer import analyze_song
from caspian.analysis.key_split import split_at_key_changes, transposed_repeat_key
from caspian.api import app
from caspian.models.chord import ChordQuality
from caspian.models.input import ChordInput, ChordLyricsLine, SectionInput, SongInput
from caspian.models.key import Key
from caspian.parsing.chord_parser import parse_chord
from caspian.parsing.registry import get_global_registry

FIXTURE = Path(__file__).parent.parent / "fixtures" / "key_change" / "half_step_up_word_per_line.txt"


def _keys(analysis):
    return [(s.name, s.key.root_name, s.key.mode) for s in analysis.sections]


def test_paste_arrives_as_one_section_without_the_split():
    song = get_global_registry().parse(FIXTURE.read_text())
    analysis = analyze_song(song)
    assert analysis.sections[0].key_change is None
    assert len([s for s in analysis.sections if s.chords]) == 2  # the sheet and the bar-line ending


def test_split_finds_the_key_change_at_the_returning_line():
    song = split_at_key_changes(get_global_registry().parse(FIXTURE.read_text()))
    analysis = analyze_song(song)
    assert _keys(analysis)[:2] == [
        ("section_1", "A", "natural_minor"),
        ("section_2", "Bb", "natural_minor"),
    ]
    second = analysis.sections[1]
    assert second.chords[0].chord.symbol == "Bbm"
    assert second.key_change is not None
    assert second.key_change.from_key.root_name == "A"
    # The instrumental ending is back in A minor.
    assert analysis.sections[-1].key.root_name == "A"


def test_named_sections_are_never_split():
    song = get_global_registry().parse(FIXTURE.read_text())
    named = song.model_copy(update={"sections": [
        s.model_copy(update={"name": "chorus"}) for s in song.sections
    ]})
    assert split_at_key_changes(named) == named


def test_one_key_song_is_left_alone():
    chords = ["C", "Am", "F", "G"] * 4
    lines = [ChordLyricsLine(chords=[(i * 4, c) for i, c in enumerate(chords[n:n + 4])], lyrics="la la la la")
             for n in range(0, 16, 4)]
    song = SongInput(sections=[SectionInput(name="section_1", chords=[ChordInput(symbol=c) for c in chords], lines=lines)])
    assert split_at_key_changes(song) == song


def test_transposed_repeat_key():
    section = SectionInput(
        name="s", chords=[ChordInput(symbol="Bbm"), ChordInput(symbol="Ab")],
        lines=[ChordLyricsLine(chords=[(0, "Bbm"), (6, "Ab")], lyrics="Hey, I am not a baby")],
    )
    earlier = [("heyiamnotababy", parse_chord("Am"), Key.from_name("A", "natural_minor"))]
    key = transposed_repeat_key(section, earlier)
    assert (key.root_name, key.mode) == ("Bb", "natural_minor")
    # A different chord quality is not the same line moved.
    earlier = [("heyiamnotababy", parse_chord("A"), Key.from_name("A", "major"))]
    assert parse_chord("A").quality == ChordQuality.MAJOR
    assert transposed_repeat_key(section, earlier) is None


def test_api_shows_the_key_change_for_the_paste():
    client = TestClient(app)
    data = client.post("/api/analyze", json={"text": FIXTURE.read_text()}).json()
    changes = [s for s in data["sections"] if s["key_change"]]
    assert changes and changes[0]["key"]["root_name"] == "Bb"


def test_lyric_line_chords_are_spelled_like_the_section_chords():
    """F#maj7 in Bb minor is spelled Gbmaj7; the lyric line must say so too,
    or the sheet can't colour it (it showed black)."""
    client = TestClient(app)
    data = client.post("/api/analyze", json={"text": FIXTURE.read_text()}).json()
    for section in data["sections"]:
        names = {c["symbol"] for c in section["chords"]}
        for line in section["lines"]:
            for _, sym in line["chords"]:
                assert sym in names, (section["name"], sym)
