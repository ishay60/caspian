"""Live bug (2026-12-02): Simon & Garfunkel "America" (UG) opened with chords
but no lyrics: the UG parser squashed each line into "chords | lyrics",
dropping chord positions, so no chord-over-lyrics lines were built."""

from pathlib import Path

from caspian.sources import ultimate_guitar as ug
from caspian.sources.converter import convert_raw_to_song_input

FIX = Path(__file__).parent / "fixtures" / "ug"


def _song(name):
    html = (FIX / name).read_text(encoding="utf-8")
    return convert_raw_to_song_input(ug.parse_tab_page(html, "https://tabs.ultimate-guitar.com/x"))


def _section(song, name):
    return next(s for s in song.sections if s.name == name)


def test_america_has_its_lyrics_with_chords_where_they_sit():
    verse = _section(_song("america-chords-1830320.html"), "Verse 1")
    first = verse.lines[0]
    assert first.lyrics == "Let us be lovers we'll marry our fortunes together"
    assert first.chords[:2] == [(0, "C"), (10, "C/B")]
    assert any("look for A  -  merica" in line.lyrics for line in verse.lines)


def test_let_it_be_keeps_its_chords_and_gains_its_lyrics():
    verse = _section(_song("let-it-be-chords-17427.html"), "Verse 1")
    assert [c.symbol for c in verse.chords][:12] == [
        "C", "G", "Am", "Am/G", "Fmaj7", "F6", "C", "G", "F", "C/E", "Dm7", "C",
    ]
    assert verse.lines[0].lyrics.strip().startswith("When I find myself in times of trouble")


def test_lyric_words_that_look_like_chords_are_not_chords():
    sections = ug.parse_ug_content("[Verse]\n[ch]C[/ch]\nAnd Em and A Bag\n")
    song = convert_raw_to_song_input(
        ug.RawChordSheet(title="t", artist="a", sections=sections, source_url="https://tabs.ultimate-guitar.com/x")
    )
    assert [c.symbol for c in song.sections[0].chords] == ["C"]
    assert song.sections[0].lines[0].lyrics == "And Em and A Bag"
