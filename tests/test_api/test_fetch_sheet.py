"""Live bugs (2026-12-02): opening a UG song showed
'Fetch failed: {"detail":"Failed to fetch: HTTP 522"}', and a song that opened
once could fail the next time because fetched sheets were never kept."""

from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from caspian import api
from caspian.sources.base import RawChordSheet, RawSection
from caspian.sources.cache import DiskCache

UG_URL = "https://tabs.ultimate-guitar.com/tab/x/y-chords-1"
SHEET = RawChordSheet(
    title="Y", artist="X", source_url=UG_URL,
    sections=[RawSection(name="Verse", lines=["| Am | F | C | G |"])],
)


def _blocked():
    req = httpx.Request("GET", UG_URL)
    return httpx.HTTPStatusError("522", request=req, response=httpx.Response(522, request=req))


def _get(client):
    return client.get("/api/fetch-sheet", params={"url": UG_URL}, headers={"Fly-Client-IP": "fetch-test"})


def test_a_blocked_site_gets_a_plain_message_not_raw_http_codes(tmp_path):
    with patch.object(api, "cache", DiskCache(tmp_path)), \
         patch.object(api.UltimateGuitarSource, "fetch", AsyncMock(side_effect=_blocked())):
        r = _get(TestClient(api.app, raise_server_exceptions=False))
    assert r.status_code == 502
    assert "Ultimate Guitar" in r.json()["detail"]
    assert "522" not in r.json()["detail"]


def test_a_failed_fetch_is_tried_once_more(tmp_path):
    # Live 13 Dec 2026: a Tab4u sheet gave 502 once and opened on the next try.
    fetch = AsyncMock(side_effect=[_blocked(), SHEET])
    with patch.object(api, "cache", DiskCache(tmp_path)), \
         patch.object(api.UltimateGuitarSource, "fetch", fetch):
        r = _get(TestClient(api.app, raise_server_exceptions=False))
    assert r.status_code == 200
    assert fetch.await_count == 2


def test_a_song_that_opened_once_keeps_opening_when_the_site_blocks_us(tmp_path):
    fetch = AsyncMock(side_effect=[SHEET, _blocked()])
    with patch.object(api, "cache", DiskCache(tmp_path)), \
         patch.object(api.UltimateGuitarSource, "fetch", fetch):
        client = TestClient(api.app, raise_server_exceptions=False)
        first, second = _get(client), _get(client)
    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["analysis"]["title"] == "Y"


# UG markup with a tab riff in the intro (written for this test, made-up words).
TAB_CONTENT = (
    "[Intro]\n"
    "[tab]e|-----0-----|-----------|\n"
    "B|---1---1---|-----------|\n"
    "G|-0-------0-|-2---------|\n"
    "D|-----------|-----------|\n"
    "A|-----------|-----------|\n"
    "E|-----------|-----------|[/tab]\n"
    "\n"
    "[Verse]\n"
    "[tab][ch]Dm[/ch]          [ch]C[/ch]\n"
    "Walking down the morning road[/tab]\n"
)


def test_a_fetched_sheet_keeps_its_tablature_in_its_section(tmp_path):
    # Live bug (2026-12-12): a searched song's tab riff was dropped; only chords showed.
    from caspian.sources.ultimate_guitar import parse_ug_content
    sheet = RawChordSheet(title="Y", artist="X", source_url=UG_URL,
                          sections=parse_ug_content(TAB_CONTENT), raw_text=TAB_CONTENT)
    with patch.object(api, "cache", DiskCache(tmp_path)), \
         patch.object(api.UltimateGuitarSource, "fetch", AsyncMock(return_value=sheet)):
        body = _get(TestClient(api.app)).json()["analysis"]
    assert [s["name"] for s in body["sections"]] == ["Intro", "Verse"]
    [tab] = body["tabs"]
    assert tab["section"] == 0
    assert tab["lines"][0] == "e|-----0-----|-----------|"


def test_a_page_cached_before_the_fix_gets_its_tablature_too(tmp_path):
    from caspian.sources.ultimate_guitar import parse_ug_content
    old = parse_ug_content(TAB_CONTENT)
    for s in old:
        s.tabs = []   # what the reader kept before it read tablature
    cache = DiskCache(tmp_path)
    cache.set(UG_URL, "ultimate_guitar",
              RawChordSheet(title="Y", artist="X", source_url=UG_URL, sections=old, raw_text=TAB_CONTENT))
    with patch.object(api, "cache", cache), \
         patch.object(api.UltimateGuitarSource, "fetch", AsyncMock(side_effect=_blocked())):
        body = _get(TestClient(api.app)).json()["analysis"]
    assert len(body["tabs"]) == 1 and body["tabs"][0]["section"] == 0


def test_each_staff_knows_the_line_it_follows():
    # Live bug (2026-12-13): on a phone, every staff of a section showed after all of
    # its chord rows, far below them, so the page looked like chords only.
    from caspian.models.key import Key
    from caspian.sources.ultimate_guitar import parse_ug_content
    content = (
        "[tab]  [ch]Bmaj7[/ch]     [ch]D7[/ch]\n"
        "              ++++[/tab]\n"
        "[tab]e|-----------|\nB|-7---------|\nG|----7------|\nD|-------9---|\nA|-----------|\nE|-----------|[/tab]\n"
        "\n"
        "[tab]  [ch]Am7[/ch]     [ch]D7[/ch]\n"
        "              ++++[/tab]\n"
        "[tab]e|-----------|\nB|-5---------|\nG|----5------|\nD|-------7---|\nA|-----------|\nE|-----------|[/tab]\n"
    )
    raw = RawChordSheet(title="Y", artist="X", source_url=UG_URL, sections=parse_ug_content(content))
    tabs = api._section_tabs(raw, Key.from_name("B", "major"))
    assert [(t.section, t.line) for t in tabs] == [(0, 1), (0, 2)]


# 2026-12-13: an Ultimate Guitar "Tab" page has staves and no chord rows. It
# opens with its staves, and when the page names no key the key is a guess
# from the notes and is flagged as one. (Made-up tab: a G major scale run.)
_STAFF = [
    "e|-----------------0-2-3-2-0-----------------|",
    "B|-----------0-1-3-----------3-1-0-----------|",
    "G|-------0-2---------------------2-0---------|",
    "D|-0-2-4-----------------------------4-2-0---|",
    "A|-------------------------------------------|",
    "E|-3---------------------------------------3-|",
]
TAB_URL = "https://tabs.ultimate-guitar.com/tab/x/y-tabs-2"


def _tab_sheet(key=None):
    return RawChordSheet(title="Y", artist="X", source_url=TAB_URL, key=key,
                         sections=[RawSection(name="Solo", tabs=list(_STAFF), tab_anchors=[0])])


def _open_tab(tmp_path, sheet):
    with patch.object(api, "cache", DiskCache(tmp_path)), \
         patch.object(api.UltimateGuitarSource, "fetch", AsyncMock(return_value=sheet)):
        return TestClient(api.app).get("/api/fetch-sheet", params={"url": TAB_URL},
                                       headers={"Fly-Client-IP": "fetch-tab-test"})


def test_a_tab_page_opens_with_its_staves_and_a_flagged_key_guess(tmp_path):
    r = _open_tab(tmp_path, _tab_sheet())
    assert r.status_code == 200
    analysis = r.json()["analysis"]
    assert len(analysis["tabs"]) == 1 and analysis["tabs"][0]["section"] == 0
    assert analysis["key_estimated"] is True
    assert analysis["key"]["root_name"] == "G"


def test_a_key_named_by_the_page_is_not_flagged_as_a_guess(tmp_path):
    r = _open_tab(tmp_path, _tab_sheet(key="Em"))
    assert r.json()["analysis"]["key_estimated"] is False


T4U_URL = "https://www.tab4u.com/tabs/songs/1_a_-_b.html"


def test_a_song_with_only_words_says_so_instead_of_opening_an_empty_page(tmp_path):
    """Live (2026-12-13): "בהעדר זמיר" on Tab4u has no chords, and the song page
    opened with a title and key but nothing under them."""
    words_only = RawChordSheet(
        title="שיר", artist="להקה", source_url=T4U_URL,
        sections=[RawSection(name="", lines=["שורה של מילים", "עוד שורה"])],
    )
    for raw in (words_only, words_only.model_copy(update={"sections": []})):
        with patch.object(api, "cache", DiskCache(tmp_path / str(len(raw.sections)))), \
             patch.object(api.Tab4uSource, "fetch", AsyncMock(return_value=raw)):
            r = TestClient(api.app, raise_server_exceptions=False).get(
                "/api/fetch-sheet", params={"url": T4U_URL}, headers={"Fly-Client-IP": "fetch-test"})
        assert r.status_code == 422
        assert "no chords" in r.json()["detail"]
        assert "Tab4u" in r.json()["detail"]


def test_a_stated_key_the_chords_contradict_is_ignored(tmp_path):
    # UG's "Atur Mitzchech" states G minor; the chords are D minor
    # (Dm C/E F Gm E/G# A Dm), found on caspian.fly.dev in the Dec 13 audit.
    sheet = RawChordSheet(
        title="Atur", artist="X", source_url=UG_URL, key="Gm",
        sections=[RawSection(name="Verse", lines=[
            "| Dm | C/E | F | Gm | E/G# | A | Dm | Bb | G7 | A | Dm |",
            "| Dm | C/E | F | Gm | E/G# | A | Dm | Eb | Gm | C | F | Gm | A | Dm |",
        ])],
    )
    with patch.object(api, "cache", DiskCache(tmp_path)), \
         patch.object(api.UltimateGuitarSource, "fetch", AsyncMock(return_value=sheet)):
        r = _get(TestClient(api.app))
    key = r.json()["analysis"]["key"]
    assert (key["root_name"], key["mode"]) == ("D", "natural_minor")


def test_a_stated_key_that_fits_is_kept(tmp_path):
    sheet = RawChordSheet(
        title="Y", artist="X", source_url=UG_URL, key="C",
        sections=[RawSection(name="Verse", lines=["| Am | F | C | G |", "| Am | F | C | G |"])],
    )
    with patch.object(api, "cache", DiskCache(tmp_path)), \
         patch.object(api.UltimateGuitarSource, "fetch", AsyncMock(return_value=sheet)):
        r = _get(TestClient(api.app))
    assert r.json()["analysis"]["key"]["root_name"] == "C"


def test_a_cached_page_gets_the_chords_ugs_tagger_missed(tmp_path):
    """Desafinado (UG 33755) was cached before the fix; reading it again kept 4 rows."""
    from caspian.sources.ultimate_guitar import parse_ug_content
    content = (
        "[ch]D7M/F#[/ch]                  E7/9\nwords of the first line here\n"
        "Em7/9              Fo       [ch]F#m7/5b[/ch]   [ch]F#m6[/ch]\nwords of the second line here\n"
        "B7/9       Em7/9 F#7/5+  Bm7/9   G#m7/5b\nwords of the third line here\n"
        "  [ch]Em7[/ch]    [ch]Cm6[/ch]    [ch]Bm6[/ch]  G/A A7/9b  [ch]D6/9[/ch]\nwords of the fourth line here\n"
    )
    cache = DiskCache(tmp_path)
    cache.set(UG_URL, "ultimate_guitar",
              RawChordSheet(title="Y", artist="X", source_url=UG_URL,
                            sections=parse_ug_content(content), raw_text=content))
    with patch.object(api, "cache", cache), \
         patch.object(api.UltimateGuitarSource, "fetch", AsyncMock(side_effect=_blocked())):
        body = _get(TestClient(api.app)).json()
    symbols = [c["symbol"] for s in body["analysis"]["sections"] for c in s["chords"]]
    assert symbols[:2] == ["D7M/F#", "E7/9"]
    assert len(symbols) == 17
