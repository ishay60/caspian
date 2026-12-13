"""Live bug (2026-12-13): searching "Free Bird" gave no version with the solo,
and an instrumental ("The Call Of Ktulu") opened as bare chord rows. Ultimate
Guitar keeps tablature on separate "Tabs" pages (search type 200), and Caspian
only asked for "Chords" pages (type 300).

The pages here are written for the tests (made-up songs and licks); only their
shape follows UG's: the js-store JSON, the "Tabs" type, the "part" field.
"""

import asyncio
import html
import json

import httpx
import pytest

from caspian.analysis.tab_key import estimate_key
from caspian.sources.base import SearchResult, rank_results, song_query
from caspian.sources.ultimate_guitar import (
    UltimateGuitarSource, parse_search_page, parse_tab_page, parse_ug_content,
)


def _store(data: dict) -> str:
    content = html.escape(json.dumps({"store": {"page": {"data": data}}}))
    return f'<html><div class="js-store" data-content="{content}"></div></html>'


def _item(kind, song, artist, version, rating, votes, part="", **extra):
    return {"type": kind, "song_name": song, "artist_name": artist, "version": version,
            "rating": rating, "votes": votes, "part": part, "tab_access_type": "public",
            "tab_url": f"https://tabs.ultimate-guitar.com/tab/x/{song}-{kind}-{version}-{part}".lower().replace(" ", "-"),
            **extra}


CHORDS_PAGE = _store({"results": [
    {"type": None, "marketing_type": "official", "song_name": "Night Heron", "artist_name": "The Reeds",
     "tab_url": "https://www.ultimate-guitar.com/pro/?x"},
    _item("Chords", "Night Heron", "The Reeds", 1, 4.8, 900),
    _item("Chords", "Night Heron", "The Reeds", 2, 4.5, 40),
    _item("Ukulele Chords", "Night Heron", "The Reeds", 1, 4.9, 30),
]})
TABS_PAGE = _store({"results": [
    {"type": None, "marketing_type": "official", "song_name": "Night Heron", "artist_name": "The Reeds",
     "tab_url": "https://www.ultimate-guitar.com/pro/?x"},
    _item("Tabs", "Night Heron", "The Reeds", 1, 4.6, 300),
    _item("Tabs", "Night Heron", "The Reeds", 1, 4.7, 120, part="solo"),
    _item("Tabs", "Night Heron", "The Reeds", 2, 4.2, 20, part="intro"),
    _item("Tabs", "Night Heron", "The Reeds", 3, 4.9, 60, tab_access_type="private"),
    _item("Pro", "Night Heron", "The Reeds", 1, 4.9, 500),
    _item("Tabs", "Slow Tide", "Instrumental Band", 1, 4.4, 50),
]})


def test_search_page_keeps_chord_sheets_and_tab_pages():
    chords = parse_search_page(CHORDS_PAGE, limit=50)
    assert [(r.kind, r.version) for r in chords] == [("chords", 1), ("chords", 2)]
    tabs = parse_search_page(TABS_PAGE, limit=50)
    # Official and private entries are skipped; a user's Guitar Pro file is kept as "gp".
    assert [(r.kind, r.title, r.part, r.version) for r in tabs] == [
        ("tab", "Night Heron", "", 1), ("tab", "Night Heron", "solo", 1),
        ("tab", "Night Heron", "intro", 2), ("gp", "Night Heron", "", 1), ("tab", "Slow Tide", "", 1),
    ]


def _results():
    return parse_search_page(CHORDS_PAGE, 50) + parse_search_page(TABS_PAGE, 50)


def test_a_song_lists_its_tabs_under_its_chord_sheet():
    top = rank_results("night heron", _results(), limit=10)
    song = top[0]
    assert (song.kind, song.version) == ("chords", 1)
    assert [v.version for v in song.versions] == [2]          # the other chord sheet
    assert [(t.part, t.version) for t in song.tabs] == [("", 1), ("solo", 1), ("intro", 2)]
    assert all(t.kind == "tab" for t in song.tabs)


def test_a_song_with_tabs_only_is_listed_by_its_best_tab():
    # An instrumental often has no chord sheet at all.
    top = rank_results("slow tide", _results(), limit=10)
    assert (top[0].title, top[0].kind, top[0].tabs) == ("Slow Tide", "tab", [])


def test_asking_for_the_solo_puts_solo_tabs_first():
    top = rank_results("night heron solo", _results(), limit=10)
    assert top[0].title == "Night Heron"                      # "solo" is not part of the name
    assert [t.part for t in top[0].tabs] == ["solo", "", "intro"]


@pytest.mark.parametrize("query, expected", [
    ("free bird solo", "free bird"), ("Free Bird tab", "Free Bird"),
    ("sultans of swing intro tabs", "sultans of swing"),
    ("solo", "solo"),                 # nothing else typed: it may be a song's name
    ("hotel california", "hotel california"),
])
def test_song_query_drops_the_words_that_say_what_is_wanted(query, expected):
    assert song_query(query) == expected


async def _search(handler, query):
    source = UltimateGuitarSource()
    source.rate_limit_delay = 0
    await source.client.aclose()
    source.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        return await source.search(query, limit=50)
    finally:
        await source.close()


def test_search_asks_for_chords_and_tabs():
    asked: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        params = dict(request.url.params)
        asked.append((params["value"], params["type"]))
        return httpx.Response(200, text=CHORDS_PAGE if params["type"] == "300" else TABS_PAGE)

    results = asyncio.run(_search(handler, "night heron solo"))
    assert sorted(asked) == [("night heron", "200"), ("night heron", "300"), ("night heron", "500")]
    assert {r.kind for r in results} == {"chords", "tab", "gp"}
    assert len({r.url for r in results}) == len(results)  # a page found by two types is listed once


def test_no_tab_pages_is_not_a_failed_search():
    # UG answers 404 when a type has no match (seen for Hebrew titles, 2026-12-13).
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params["type"] == "200":
            return httpx.Response(404, text="Not Found")
        return httpx.Response(200, text=CHORDS_PAGE)

    results = asyncio.run(_search(handler, "night heron"))
    assert [r.kind for r in results] == ["chords", "chords"]


# A tab page as UG stores it: captions over [tab] blocks, no [ch] chords.
TAB_PAGE_CONTENT = (
    "Tabbed by nobody, written for a test\r\n\r\n"
    "Main riff\r\n"
    "[tab]e|-----------------|-----------------|\r\n"
    "B|-----------------|-----------------|\r\n"
    "G|-------2---4-----|-------2---0-----|\r\n"
    "D|---2-4---4---4-2-|---2-4---4---4-2-|\r\n"
    "A|-0---------------|-0---------------|\r\n"
    "E|-----------------|-----------------|[/tab]\r\n"
    "\r\n"
    "Play the main riff twice more, then let the last note ring for a while\r\n"
    "\r\n"
    "Solo:\r\n"
    "[tab]e|--12-14-12-----------|--12b14--12-9--------|\r\n"
    "B|-----------14-12-----|--------------12-10--|\r\n"
    "G|-----------------13--|--------------------11|\r\n"
    "D|---------------------|---------------------|\r\n"
    "A|---------------------|---------------------|\r\n"
    "E|---------------------|---------------------|[/tab]\r\n"
    "  PM-------|   let ring\r\n"
    "[tab]e|-----------------|\r\n"
    "B|-----------------|\r\n"
    "G|-----------------|\r\n"
    "D|-----------------|\r\n"
    "A|-2-2-2-2-4-4-4-4-|\r\n"
    "E|-0-0-0-0-2-2-2-2-|[/tab]\r\n"
)


def test_tab_page_captions_name_its_parts():
    sections = parse_ug_content(TAB_PAGE_CONTENT)
    assert [s.name for s in sections] == ["Main riff", "Solo"]
    assert [len(s.tab_anchors) for s in sections] == [1, 2]   # staves per part
    assert all(s.lines == [] for s in sections)


def _tab_page(versions):
    return _store({
        "tab": {"song_name": "Night Heron", "artist_name": "The Reeds", "type": "Tabs", "tonality_name": ""},
        "tab_view": {"wiki_tab": {"content": TAB_PAGE_CONTENT}, "meta": [], "versions": versions},
    })


def test_tab_page_takes_its_key_from_the_songs_other_versions():
    # A tab page states no key; "meta" is an empty list there, not a dict.
    raw = parse_tab_page(_tab_page([{"type": "Tabs", "tonality_name": ""}, {"type": "Official", "tonality_name": "A"}]), "u")
    assert (raw.title, raw.key) == ("Night Heron", "A")
    assert parse_tab_page(_tab_page([]), "u").key is None


def test_key_guess_from_notes():
    c_major = [60, 62, 64, 65, 67, 69, 71, 72, 60, 64, 67, 60, 67, 64, 60, 72]
    assert estimate_key(c_major) == "C"
    a_minor = [57, 59, 60, 62, 64, 65, 68, 69, 57, 60, 64, 57, 64, 60, 57, 69]
    assert estimate_key(a_minor) == "Am"
    assert estimate_key([60, 64, 67]) is None                 # too few notes to say


def test_apostrophes_do_not_split_a_word():
    # Live (2026-12-13): "can't stop" ranked "Can't Stop Praising" over UG's "Cant Stop".
    results = [
        SearchResult(source="ultimate_guitar", title="Can't Stop Praising", artist="A", url="u1"),
        SearchResult(source="ultimate_guitar", title="Cant Stop", artist="B", url="u2", rating=4.9, rating_count=2000),
    ]
    assert rank_results("can't stop", results, limit=5)[0].title == "Cant Stop"


def test_asking_for_a_tab_puts_songs_with_tablature_first():
    results = [
        SearchResult(source="ultimate_guitar", title="Tower Song", artist="Writer", url="u1", rating=4.8, rating_count=1500),
        SearchResult(source="ultimate_guitar", title="Tower Song", artist="Player", url="u2", rating=4.7, rating_count=1400),
        SearchResult(source="ultimate_guitar", title="Tower Song", artist="Player", url="u3", rating=4.6, rating_count=300, kind="tab"),
    ]
    assert [r.artist for r in rank_results("tower song", results, limit=5)] == ["Writer", "Player"]
    assert [r.artist for r in rank_results("tower song tab", results, limit=5)] == ["Player", "Writer"]


def test_a_caption_written_after_a_bar_line_loses_the_bar():
    # UG's Pink Floyd "Shine On You Crazy Diamond Part I - V" tab (13 Dec 2026)
    # captions a staff "|Guitar 2", lined up under the bar lines above it.
    content = (
        "[tab]e|-----|\r\nB|-----|\r\nG|-----|\r\nD|--14-|\r\nA|-----|\r\nE|-----|[/tab]\r\n"
        "          |          \r\n"
        "[tab]          |Guitar 2          \r\n"
        "          e|-----|\r\n          B|-----|\r\n          G|-----|\r\n"
        "          D|--12-|\r\n          A|-----|\r\n          E|-----|[/tab]\r\n"
    )
    assert [s.name for s in parse_ug_content(content)] == ["Tab", "Guitar 2"]


# Guitar Pro search (type 500), shaped like UG's answer for "master of puppets" (13 Dec 2026):
# UG's own paid entries first (no type, a marketing_type), then users' files of type "Pro".
GP_PAGE = _store({"results": [
    {"type": None, "marketing_type": "official", "song_name": "Night Heron", "artist_name": "The Reeds",
     "tab_url": "https://www.ultimate-guitar.com/pro/?x"},
    {"type": None, "marketing_type": "TabPro", "song_name": "Night Heron", "artist_name": "The Reeds",
     "tab_url": "https://www.ultimate-guitar.com/pro/?y"},
    _item("Pro", "Night Heron", "The Reeds", 1, 3.2, 5),
    _item("Pro", "Night Heron", "The Reeds", 2, 4.6, 13),
    _item("Pro", "Night Heron", "The Reeds", 3, 4.3, 22),
    _item("Pro", "Night Heron", "The Reeds", 4, 0, 0),
    _item("Pro", "Lone Gp Song", "The Reeds", 1, 4.5, 40),
]})


def test_guitar_pro_files_join_their_songs_card():
    gp = parse_search_page(GP_PAGE, 50)
    assert {r.kind for r in gp} == {"gp"}                    # UG's paid entries are left out
    top = rank_results("night heron", parse_search_page(CHORDS_PAGE, 50) + gp, limit=10)
    assert (top[0].kind, top[0].version) == ("chords", 1)
    assert [g.version for g in top[0].gp_files] == [3, 2, 1]  # best three by rating and votes
    assert top[0].tabs == []


def test_a_song_with_guitar_pro_files_only_gets_no_card():
    # Caspian can't open a Guitar Pro file from the search, so it isn't a song to open.
    top = rank_results("lone gp song", parse_search_page(GP_PAGE, 50), limit=10)
    assert top == []


def test_guitar_pro_files_dont_change_the_tab_order():
    top = rank_results("night heron solo", _results() + parse_search_page(GP_PAGE, 50), limit=10)
    assert [t.part for t in top[0].tabs] == ["solo", "", "intro"]
    assert len(top[0].gp_files) == 3
