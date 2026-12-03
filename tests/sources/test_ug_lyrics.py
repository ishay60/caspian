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


# Live bug (2026-12-03): Beatles "Strawberry Fields Forever" (UG ver 4) dropped
# "Strawberry fields" from every chorus (a lyric line with no chord over it),
# showed the chord-fingering legend as a "Tab" section, and showed the Intro's
# "(2/4)" time marker as a lyric.
_SFF = "strawberry-fields-forever-chords-728419.html"


def test_strawberry_fields_chorus_keeps_its_unchorded_line():
    song = _song(_SFF)
    chorus = _section(song, "Chorus 1")
    assert [line.lyrics.strip() for line in chorus.lines] == [
        "Let me take you down,",
        "'cause I'm going to",
        "Strawberry fields",
        "Nothing is real",
        "And nothing to get hung about",
        "Strawberry fields forever",
    ]
    assert chorus.lines[2].chords == []
    # The unchorded line adds no chords.
    assert [c.symbol for c in chorus.chords] == ["A", "Em7", "F#7", "D", "F#7", "Dmaj7", "A"]
    for name in ("Chorus 2", "Chorus 3", "Chorus 4"):
        assert "Strawberry fields" in [ln.lyrics.strip() for ln in _section(song, name).lines]


def test_strawberry_fields_has_no_legend_section_or_meter_lyric():
    song = _song(_SFF)
    assert [s.name for s in song.sections] == [
        "Intro", "Chorus 1", "Verse 1", "Chorus 2", "Verse 2",
        "Chorus 3", "Verse 3", "Chorus 4", "Outro",
    ]
    intro = _section(song, "Intro")
    assert [c.symbol for c in intro.chords] == ["E", "Emaj7", "E7", "F#m", "E", "D", "A"]
    assert intro.lines == []  # no "(2/4)" under the chords


def test_free_text_after_the_last_chords_is_still_dropped():
    sections = ug.parse_ug_content(
        "[Verse]\n[ch]C[/ch]\nWords here\n\nunchorded words\n[ch]G[/ch]\nMore words\n\nTrailing note\n"
    )
    assert sections[0].lines == ["C", "Words here", "unchorded words", "G", "More words"]


def test_notes_between_chord_lines_are_not_lyrics():
    # America's "|   = LINK   |" and Hallelujah's "You can also arpeggiate the
    # chords:" (before tablature) sit between chord lines but aren't sung.
    for name in ("america-chords-1830320.html", "hallelujah-chords-64977.html"):
        lyrics = [ln.lyrics for s in _song(name).sections for ln in s.lines if not ln.chords]
        assert lyrics == [], name
