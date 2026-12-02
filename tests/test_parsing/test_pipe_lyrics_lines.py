"""Live (2026-12-03): a song pasted as 'chords | lyrics' showed only its chords
in the Play view; the words were dropped."""

from caspian.models.input import ChordLyricsLine
from caspian.parsing.input_parser import parse_format_a


def lines_of(text):
    return [s.lines for s in parse_format_a(text).sections]


def test_pipe_lines_keep_their_words():
    (verse,) = lines_of("[verse]\nC G | first line words\nAm F | second line here")
    assert verse == [
        ChordLyricsLine(chords=[(0, "C"), (2, "G")], lyrics="first line words", aligned=False),
        ChordLyricsLine(chords=[(0, "Am"), (3, "F")], lyrics="second line here", aligned=False),
    ]


def test_hebrew_pipe_line_chords_are_in_playing_order():
    (chorus,) = lines_of("[chorus]\nDm G C | שלום עולם")
    assert [sym for _, sym in chorus[0].chords] == ["C", "G", "Dm"]
    assert chorus[0].lyrics == "שלום עולם"


def test_chord_only_lines_stay_in_a_section_with_lyrics():
    """Otherwise the Play view, which shows a section's lines, would drop them."""
    (verse,) = lines_of("[verse]\nC G Am F\nC G | words here")
    assert [(l.lyrics, [s for _, s in l.chords]) for l in verse] == [
        ("", ["C", "G", "Am", "F"]),
        ("words here", ["C", "G"]),
    ]
