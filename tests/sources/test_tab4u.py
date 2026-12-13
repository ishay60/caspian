"""Offline tests for the Tab4u adapter against saved pages (fetched 2026-12-02).

Expected sequences are chronological. Tab4u renders ``td.chords`` rows LTR and
right-aligned above RTL Hebrew lyrics, so on lines with Hebrew lyrics the
rightmost chord on the page is played first (e.g. the page shows
"Am/E   D#dim" over "יש אולי סיכוי קרוב": D#dim sits over "אולי",
Am/E over "קרוב"). English songs use ``td.chords_en`` and read LTR.
"""

from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from caspian.parsing.chord_parser import parse_chord
from caspian.sources.converter import convert_raw_to_song_input
from caspian.sources.tab4u import parse_search_results, parse_song_page

FIXTURES = Path(__file__).parent / "fixtures" / "tab4u"
BASE = "https://www.tab4u.com/tabs/songs/"

INTRO = "Am Am D D Am Am D D C C Am B Em Em Em E"
OUTRO_ROW = "Am Am D D Am Am D D C C Am B Em Em Em E"
VERSE_1 = "Am D C Am B Em C E Am D Am D C Am B Em F Am"
VERSE_N = "Am D C Am B Em C E Am D Am D C Am B Em F E Am"
CHORUS = (
    "E7 A E7 A F G C Gsus4 C F C Am "
    "Bm7b5 Am/C A/C# Dm D#dim Am/E F F#dim Dm E Am D"
)
YOM_SHISHI = [
    ("פתיחה", f"{INTRO} {INTRO} Am Am D"),
    ("", VERSE_1),
    ("מעבר", "D Am B7sus4"),
    ("", CHORUS),
    ("", VERSE_N),
    ("מעבר", "D Am B7sus4"),
    ("", CHORUS),
    ("", VERSE_N),
    ("מעבר", "D Am B7sus4"),
    ("", CHORUS),
    ("מעבר", "Am C Am C"),
    ("", VERSE_N),
    ("מעבר", "Am C Am C"),
    ("סיום", "D D Am Am D D C C Am B Em Em Em E " + " ".join([OUTRO_ROW] * 5)),
]

LIB_VERSE = "C G Am F F6 C G F C C G Am F F6 C G F C"
LIB_CHORUS = "Am G F C C G F C"
LET_IT_BE = [
    ("intro", "C G Am F F6 C G F C"),
    ("", LIB_VERSE),
    ("Chorus", LIB_CHORUS),
    ("", LIB_VERSE),
    ("", f"{LIB_CHORUS} {LIB_CHORUS}"),
    ("Bridge", "F C G F C"),
    ("Solo", "C G Am F C G F C G F C Am F C G"),
    ("", LIB_CHORUS),
    ("", LIB_VERSE),
    ("", f"{LIB_CHORUS} {LIB_CHORUS}"),
    ("Bridge", "G Am C C"),
    ("Ending", ""),
    ("Bridge", "G Am C C F C G F C"),
]

ANI_OHEV_OTACH = [
    ("פתיחה", "G D C C9 C"),
    ("", "G D C C9 G D C C9 G D C C9 G D C C9 D D C C9 G D C C9 D D C Bm Am"),
    ("", "G D C C9 G D C C9 G D C C9 G D C C9 D C C9 G D C C9 D D C Bm Am"),
    ("פזמון", "G C G G D G G C G D G G C G G D G G C G G D"),
    ("", "G D C C9 G D C C9 G D C C9 G D C C9 D C C9 G D C C9 D C Bm Am"),
    ("פזמון", ""),
    ("מעבר", "G C G D"),
    ("פזמון", ""),
    ("מעבר", "C9 D G C9"),
    ("", "G D C G"),
    ("מעבר", "C9 D G C9"),
    ("סיום", "G C9 C9 D"),
]

SONGS = [
    ("71588_yom_shishi_chazar.html", "יום שישי חזר", "מתי כספי", YOM_SHISHI),
    ("2760_let_it_be.html", "Let It Be", "The Beatles", LET_IT_BE),
    ("1270_ani_ohev_otach.html", "אני אוהב אותך", "החברים של נטאשה", ANI_OHEV_OTACH),
]


def _load(name: str) -> tuple[str, object]:
    html = (FIXTURES / name).read_text(encoding="utf-8")
    return html, convert_raw_to_song_input(parse_song_page(html, BASE + name))


@pytest.mark.parametrize("fixture,title,artist,expected", SONGS)
def test_exact_sections_and_chords(fixture, title, artist, expected):
    _, song = _load(fixture)
    assert (song.title, song.artist) == (title, artist)
    actual = [(s.name, " ".join(c.symbol for c in s.chords)) for s in song.sections]
    assert actual == expected


@pytest.mark.parametrize("fixture", [s[0] for s in SONGS])
def test_no_chord_dropped_and_all_parse(fixture):
    html, song = _load(fixture)
    spans = [
        sp.get_text()
        for sp in BeautifulSoup(html, "lxml").select("#songContentTPL span.c_C")
    ]
    converted = [c.symbol for s in song.sections for c in s.chords]
    assert len(converted) == len(spans)
    for symbol in set(spans) | set(converted):
        parse_chord(symbol)  # raises on unknown spelling


def test_yom_shishi_chorus_chronological():
    """The chromatic-bass passage, read right-to-left as the page lays it out."""
    _, song = _load("71588_yom_shishi_chazar.html")
    chorus = [c.symbol for c in song.sections[3].chords]
    assert chorus[-8:] == ["D#dim", "Am/E", "F", "F#dim", "Dm", "E", "Am", "D"]
    line = song.sections[3].lines[5]
    assert line.lyrics == "יש אולי סיכוי קרוב"
    assert line.chords == [(0, "Am/E"), (9, "D#dim")]  # page columns


@pytest.mark.parametrize(
    "fixture,first",
    [
        (
            "search_yom_shishi_chazar.html",
            ("יום שישי חזר", "מתי כספי", BASE + "71588_%D7%9E%D7%AA%D7%99_%D7%9B%D7%A1%D7%A4%D7%99_-_%D7%99%D7%95%D7%9D_%D7%A9%D7%99%D7%A9%D7%99_%D7%97%D7%96%D7%A8.html"),
        ),
        (
            "search_let_it_be.html",
            ("Let It Be", "The Beatles", BASE + "2760_The_Beatles_-_Let_It_Be.html"),
        ),
    ],
)
def test_search_results(fixture, first):
    html = (FIXTURES / fixture).read_text(encoding="utf-8")
    results = parse_search_results(html, "https://www.tab4u.com/resultsSimple?tab=songs", limit=5)
    assert len(results) == 5
    assert (results[0].title, results[0].artist, results[0].url) == first
    assert all(r.source == "tab4u" for r in results)


def test_duet_title_is_just_the_song_name():
    """Live (2026-12-02): the title read 'לקחת את ידי בידך של מתי כספי ו יהודית רביץ'."""
    html = (FIXTURES / "lakachta_et_yadi.html").read_text(encoding="utf-8")
    sheet = parse_song_page(html, "https://www.tab4u.com/x")
    assert sheet.title == "לקחת את ידי בידך"
    assert sheet.artist == "מתי כספי ויהודית רביץ"


# Tab4u puts tablature in td.tabs rows, one string per row (seen on 9 of 15
# real pages, 2026-12-13). The page below is made up.
_TAB_PAGE = """<html><body><h1>אקורדים לשיר גאות שקטה של <a class="artistTitle">להקת הבדיקה</a></h1>
<div id="songContentTPL">
<table><tr><td class="song">פתיחה:</td></tr>
<tr><td class="tabs">e|--0--2--3--|</td></tr><tr><td class="tabs">B|--1--3--0--|</td></tr>
<tr><td class="tabs">G|--0--2--0--|</td></tr><tr><td class="tabs">D|--2--0--0--|</td></tr>
<tr><td class="tabs">A|--3-----2--|</td></tr><tr><td class="tabs">E|--------3--|</td></tr></table>
<br>
<table><tr><td class="song">בית:</td></tr>
<tr><td class="chords">G&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;C</td></tr><tr><td class="song">הים חוזר אל החוף</td></tr></table>
</div></body></html>"""


def test_tablature_rows_stay_with_their_section():
    sheet = parse_song_page(_TAB_PAGE, "https://www.tab4u.com/tabs/songs/1_x.html")
    intro = sheet.sections[0]
    assert intro.name == "פתיחה"
    assert intro.tabs[0] == "e|--0--2--3--|" and len(intro.tabs) == 6
    assert intro.tab_anchors == [0]
    verse = sheet.sections[1]
    assert verse.name == "בית" and not verse.tabs
    assert any("G" in line for line in verse.lines)


# Live bug (2026-12-13): "בהעדר זמיר" (הדורבנים) opened as an empty song page.
# Tab4u has only the words of that song: its search row says "ללא אקורדים" and
# the song page holds plain lines with <br>, no chord tables. Markup copied from
# the live pages, with made-up words.
NO_CHORDS_SEARCH = """<html><body>
<div class="recUpUnit ruSongUnit"><a class="ruSongLink songLinkT" href="tabs/songs/1_a_-_b.html">
<span class="ruArtPhoto relZ"></span><div class="artAndSI19">
<div class="sNameI19">שיר בלי אקורדים /</div><div class="aNameI19">להקה</div>
<span class="noChordsWarn">ללא אקורדים</span></div></a></div>
<div class="recUpUnit ruSongUnit"><a class="ruSongLink songLinkT" href="tabs/songs/2_a_-_c.html">
<span class="ruArtPhoto relZ"></span><div class="artAndSI19">
<div class="sNameI19">שיר עם אקורדים /</div><div class="aNameI19">להקה</div></div></a></div>
</body></html>"""

LYRICS_ONLY_PAGE = """<html><body>
<h1>אקורדים לשיר שיר בלי אקורדים של <a class="artistTitle">להקה</a></h1>
<div align="right" id="songContentTPL">
  שורה ראשונה של מילים<br/>
  שורה שנייה של מילים<br/>
  <br/>
  בית שני בלי אקורדים<br/>
</div></body></html>"""


def test_search_marks_a_song_tab4u_has_no_chords_for():
    results = parse_search_results(NO_CHORDS_SEARCH, "https://www.tab4u.com/resultsSimple?tab=songs")
    assert [(r.title, r.kind) for r in results] == [
        ("שיר בלי אקורדים", "lyrics"),
        ("שיר עם אקורדים", "chords"),
    ]


def test_a_lyrics_only_page_has_no_chords_to_analyze():
    sheet = parse_song_page(LYRICS_ONLY_PAGE, BASE + "1_a_-_b.html")
    assert sheet.title == "שיר בלי אקורדים"
    song = convert_raw_to_song_input(sheet)
    assert not any(s.chords for s in song.sections)
