""""Send to Caspian": a song page sent from the user's own browser (14 Dec 2026).

Ultimate Guitar refuses Caspian's server, so the user's browser sends the
page's song data instead; the server must never fetch the page in this flow.
The sheets here are made up; their shape follows a live UG page's
window.UGAPP.store.page.data and a live Tab4u page (checked 14 Dec 2026).
"""

import json
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from caspian import api

UG_URL = "https://tabs.ultimate-guitar.com/tab/someone/made-up-song-chords-1"
UG_DATA = {
    "tab": {"song_name": "Made Up Song", "artist_name": "Someone", "tonality_name": "G"},
    "tab_view": {
        "wiki_tab": {"content": "[Verse]\r\n[tab][ch]G[/ch]       [ch]C[/ch]\r\nWalking down the road[/tab]\r\n"
                                "[tab][ch]D[/ch]       [ch]G[/ch]\r\nSinging all the way[/tab]\r\n"},
        "meta": {"capo": 0, "tuning": {"name": "Standard", "value": "E A D G B E"}},
        "versions": [],
    },
}
TAB4U_URL = "https://www.tab4u.com/tabs/songs/1_made_up.html"
TAB4U_HTML = (
    '<h1><font>אקורדים לשיר <span class="songNameInH1">שיר בדוי</span> של '
    '<a class="artistTitle" href="#">זמר</a></font></h1>'
    '<div id="songContentTPL"><table>'
    '<tr><td class="chords">Am&nbsp;&nbsp;&nbsp;&nbsp;F</td></tr>'
    '<tr><td class="song">שורה ראשונה פה</td></tr>'
    '<tr><td class="chords">C&nbsp;&nbsp;&nbsp;&nbsp;G</td></tr>'
    '<tr><td class="song">שורה שנייה שם</td></tr>'
    '</table></div>'
)


def _send(client, payload):
    return client.post("/api/send", data={"payload": json.dumps(payload)}, follow_redirects=False)


def _open(client, payload):
    r = _send(client, payload)
    assert r.status_code == 303
    loc = r.headers["location"]
    assert loc.startswith("/#send=")
    return client.get(f"/api/send/{loc.split('=', 1)[1]}")


def test_an_ultimate_guitar_page_opens_without_fetching_it():
    fetch = AsyncMock(side_effect=AssertionError("must not fetch UG"))
    with patch.object(api.UltimateGuitarSource, "fetch", fetch):
        r = _open(TestClient(api.app), {"v": 1, "site": "ug", "url": UG_URL, "data": UG_DATA})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["site"] == "Ultimate Guitar"
    assert body["analysis"]["title"] == "Made Up Song"
    assert body["analysis"]["key"]["root_name"] == "G"
    chords = [c["symbol"] for s in body["analysis"]["sections"] for c in s["chords"]]
    assert chords[:4] == ["G", "C", "D", "G"]
    assert "Walking down the road" in body["input_text"]
    fetch.assert_not_awaited()


def test_a_tab4u_page_opens_from_its_html():
    fetch = AsyncMock(side_effect=AssertionError("must not fetch Tab4u"))
    with patch.object(api.Tab4uSource, "fetch", fetch):
        r = _open(TestClient(api.app), {"v": 1, "site": "tab4u", "url": TAB4U_URL, "html": TAB4U_HTML})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["analysis"]["title"] == "שיר בדוי"
    chords = [c["symbol"] for s in body["analysis"]["sections"] for c in s["chords"]]
    assert sorted(chords) == ["Am", "C", "F", "G"]


def test_another_site_sends_its_text_for_the_paste_reader():
    r = _open(TestClient(api.app), {"v": 1, "site": "page", "url": "https://example.com/song",
                                    "text": "Am  F\nwords here\nC  G\nmore words"})
    assert r.status_code == 200
    body = r.json()
    assert body["analysis"] is None
    assert body["input_text"].startswith("Am  F")


def test_a_ug_claim_from_another_address_is_read_as_text_only():
    # "site": "ug" with someone else's address is not trusted as a UG page.
    r = _open(TestClient(api.app), {"v": 1, "site": "ug", "url": "https://evil.example/ultimate-guitar.com",
                                    "data": UG_DATA, "text": "C G"})
    assert r.status_code == 200
    assert r.json()["analysis"] is None


def test_a_page_with_no_chords_says_so():
    r = _open(TestClient(api.app), {"v": 1, "site": "page", "url": "https://example.com", "text": "  "})
    assert r.status_code == 422


def test_an_unknown_or_expired_send_says_so():
    assert TestClient(api.app).get("/api/send/nope").status_code == 404


def test_a_huge_page_is_refused():
    r = _send(TestClient(api.app), {"site": "page", "text": "x" * 400_000})
    assert r.status_code == 413


def test_bad_payload_is_refused():
    r = TestClient(api.app).post("/api/send", data={"payload": "not json"}, follow_redirects=False)
    assert r.status_code == 400


def test_send_opened_without_a_song_shows_how_to_send_one():
    r = TestClient(api.app).get("/api/send", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/#send-to-caspian"
