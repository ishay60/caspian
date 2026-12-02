"""Offline tests for the Ultimate Guitar source, against saved raw pages (fixtures/ug)."""

from pathlib import Path

import pytest

from caspian.parsing.chord_parser import parse_chord
from caspian.sources.converter import convert_raw_to_song_input
from caspian.sources.ultimate_guitar import parse_search_page, parse_tab_page, parse_ug_content

FIXTURES = Path(__file__).parent / "fixtures" / "ug"

_LIB_V = "C G Am Am/G Fmaj7 F6 C G F C/E Dm7 C"
_LIB_C = "Am G F C C G F C/E Dm7 C"
_HAL_V = "G Em G Em C D G D G C D Em C D B7 Em C Em C G D G D"
_HAL_O = "C Em C G D"
_WW_V = "Em7 G Dsus4 A7sus4 "
_WW_B = "Cadd9 Dsus4 Em7 Cadd9 Dsus4 Em7 Cadd9 Dsus4 G G/F# Em7 G A7sus4"
_WW_C = "Cadd9 Em7 G Em7 "

# Exact per-section chord sequences as written on the page (repeat marks like "x4" not expanded).
SONGS = {
    "let-it-be-chords-17427.html": (
        "Let It Be", "The Beatles", "C", "major", [
            ("Intro", "C G Am Fmaj7 F6 C G F C/E Dm7 C"),
            ("Verse 1", f"{_LIB_V} {_LIB_V}"),
            ("Chorus", _LIB_C),
            ("Verse 2", f"{_LIB_V} {_LIB_V}"),
            ("Chorus", f"{_LIB_C} {_LIB_C}"),
            ("Instrumental", "F C/E Dm7 C Bb F/A G F C"),
            ("Solo", "C G Am F C G F C"),
            ("Chorus", _LIB_C),
            ("Verse 3", f"{_LIB_V} {_LIB_V}"),
            ("Chorus", f"{_LIB_C} {_LIB_C} {_LIB_C}"),
            ("Outro", "F C/E Dm7 C Bb F/A G F C"),
        ],
    ),
    # Capo 5: UG's key is the sounding key (C); the chords are G-shapes, so key is G.
    "hallelujah-chords-64977.html": (
        "Hallelujah", "Leonard Cohen", "G", "major", [
            ("Verse 1", _HAL_V),
            ("Verse 2", _HAL_V),
            ("Verse 3", _HAL_V),
            ("Verse 4", "G Em G Em C D G D G C D Em C D B7 Em"),
            # Last five come from the page's "you can also arpeggiate" tab under [Outro].
            ("Outro", f"{_HAL_O} {_HAL_O} {_HAL_O} {_HAL_O} G G Em C D B7"),
        ],
    ),
    # Capo 2: sounding key F#m, Em-shapes. The fingering legend before [Intro] is not chords.
    "wonderwall-chords-39144.html": (
        "Wonderwall", "Oasis", "Em", "natural_minor", [
            ("Intro", "Em7 G Dsus4 A7sus4"),
            ("Verse 1", _WW_V * 3 + "Cadd9 Dsus4 A7sus4"),
            ("Verse 2", (_WW_V * 4).strip()),
            ("Bridge 1", _WW_B),
            ("Chorus", (_WW_C * 4).strip()),
            ("Verse 3", (_WW_V * 4).strip()),
            ("Bridge 2", _WW_B),
            ("Chorus", (_WW_C * 8).strip()),
            ("Outro", (_WW_C * 4).strip()),
            ("Instrumental", "Cadd9 Em7 G Em7"),
        ],
    ),
}


@pytest.mark.parametrize("fixture", SONGS)
def test_fetched_sheet_converts_to_exact_page_chords(fixture):
    title, artist, key, mode, expected = SONGS[fixture]
    html = (FIXTURES / fixture).read_text(encoding="utf-8")
    url = f"https://tabs.ultimate-guitar.com/tab/x/{fixture[:-5]}"

    song = convert_raw_to_song_input(parse_tab_page(html, url))

    assert (song.title, song.artist, song.key, song.key_mode) == (title, artist, key, mode)
    actual = [(s.name, " ".join(c.symbol for c in s.chords)) for s in song.sections]
    assert actual == expected
    assert all(not s.bars for s in song.sections)
    for section in song.sections:
        for chord in section.chords:
            parse_chord(chord.symbol)  # must not raise: nothing silently dropped


def test_lyrics_attached_to_their_chords():
    html = (FIXTURES / "let-it-be-chords-17427.html").read_text(encoding="utf-8")
    verse = convert_raw_to_song_input(parse_tab_page(html, "u")).sections[1]
    assert verse.chords[0].symbol == "C"
    assert verse.chords[0].lyrics == "When I find myself in times of trouble, Mother Mary comes to me"


def test_search_page_keeps_only_user_chord_sheets():
    html = (FIXTURES / "search-let-it-be.html").read_text(encoding="utf-8")
    results = parse_search_page(html, limit=3)

    # The first raw result is an "official" pro entry with no type/rating; it must be skipped.
    assert [(r.title, r.artist, r.url) for r in results] == [
        ("Let It Be", "The Beatles", "https://tabs.ultimate-guitar.com/tab/the-beatles/let-it-be-chords-1890073"),
        ("Let It Be", "The Beatles", "https://tabs.ultimate-guitar.com/tab/the-beatles/let-it-be-chords-17427"),
        ("Let It Be", "The Beatles", "https://tabs.ultimate-guitar.com/tab/the-beatles/let-it-be-chords-60690"),
    ]
    assert results[1].rating == pytest.approx(4.81173)
    assert results[1].rating_count == 14296
    assert len(parse_search_page(html, limit=50)) == 50
    assert all("/tab/" in r.url and "-chords-" in r.url for r in parse_search_page(html, limit=50))


def test_markup_header_with_inline_chords_and_tab_staff():
    content = (
        "[Intro] [ch]Am[/ch] [ch]G[/ch]  x2\n"
        "[tab][ch]C[/ch]   [ch]G/B[/ch]\n"
        "e|---0---|---3---|[/tab]\n"
        "Bridge Ends Here And Below Are Words\n"
    )
    sections = parse_ug_content(content)
    assert [(s.name, s.lines) for s in sections] == [("Intro", ["Am G |", "C G/B |"])]
