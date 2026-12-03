"""A chord sheet copied as text from Ultimate Guitar (chords over English lyrics)."""

from pathlib import Path

from caspian.parsing.chords_over_lyrics import looks_like_chords_over_lyrics
from caspian.parsing.registry import get_global_registry

FIXTURE = Path(__file__).parent.parent / "fixtures" / "life_on_mars_ug_paste.txt"


def _parse(text):
    return get_global_registry().parse(text)


def test_life_on_mars_paste_reads_like_the_sheet():
    # Pasted 2026-12-03 from UG's "Life On Mars" ver 7. Before: the fingering
    # legend became a "default" section and "But", "And", "For" were chords.
    song = _parse(FIXTURE.read_text())
    names = [s.name for s in song.sections]
    assert names == ["Verse 1", "Pre-Chorus", "Chorus", "Bridge", "Verse 2", "Pre-Chorus", "Chorus", "Outro"]
    symbols = {c.symbol for s in song.sections for c in s.chords}
    assert not symbols & {"But", "And", "For", "Amerika"}
    verse = [c.symbol for c in song.sections[0].chords]
    assert verse == ["F", "Am", "Cm/Eb", "D7", "Gm", "Bb", "C7", "F",
                     "F", "Am", "Cm/Eb", "D7", "Gm", "Bb", "C7"]
    chorus = [c.symbol for c in song.sections[2].chords]
    assert chorus[-4:] == ["Gm7", "Gbaug", "Bb/F", "C/E"]
    assert [c.symbol for c in song.sections[3].chords] == ["F", "Gbdim", "Gm", "Ddim", "Am", "Bb", "Bbm"]


def test_lyrics_stay_with_their_chord_row():
    song = _parse(FIXTURE.read_text())
    first = song.sections[0].lines[0]
    assert first.lyrics.startswith("It's a god-awful small affair")
    assert [sym for _, sym in first.chords] == ["F", "Am", "Cm/Eb"]


def test_without_section_headers():
    text = "\n".join(ln for ln in FIXTURE.read_text().split("\n") if not ln.startswith("["))
    song = _parse(text)
    symbols = [c.symbol for s in song.sections for c in s.chords]
    assert symbols[:8] == ["F", "Am", "Cm/Eb", "D7", "Gm", "Bb", "C7", "F"]
    assert "But" not in symbols


def test_hebrew_and_pipe_sheets_keep_their_reader():
    assert not looks_like_chords_over_lyrics("[verse]\nAm C\nשלום לך\nG F\nעוד שורה")
    assert not looks_like_chords_over_lyrics("[verse]\nAm C | words here\nG F | more words")
