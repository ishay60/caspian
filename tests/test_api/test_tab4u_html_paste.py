"""Pasting a whole Tab4u song page (view source / saved page) into the paste box.

Before (found 2 Dec 2026, fixed 13 Dec): the paste reader looked for the old
site's markup (div.song_words, pre.chords), found nothing and analyzed the raw
HTML: title "<!DOCTYPE html ...", chords like "E1" and "D7" read out of URLs.
It now reads the page with the same reader as a searched Tab4u song.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from caspian import api
from caspian.parsing.registry import FormatDetector, InputFormat

PAGES = Path(__file__).parents[1] / "sources" / "fixtures" / "tab4u"


@pytest.mark.parametrize("page, title, artist, first_chords", [
    ("71588_yom_shishi_chazar.html", "יום שישי חזר", "מתי כספי", ["Am", "Am", "D", "D", "Am"]),
    ("1270_ani_ohev_otach.html", "אני אוהב אותך", "החברים של נטאשה", ["G", "D", "C", "C9", "C"]),
    ("2760_let_it_be.html", "Let It Be", "The Beatles", ["C", "G", "Am", "F", "F6"]),
])
def test_a_pasted_tab4u_page_opens_like_the_searched_song(page, title, artist, first_chords):
    html = (PAGES / page).read_text(encoding="utf-8")
    assert FormatDetector.detect(html) == InputFormat.TAB4U_HTML
    r = TestClient(api.app).post("/api/analyze", json={"text": html})
    assert r.status_code == 200
    song = r.json()
    assert (song["title"], song["artist"]) == (title, artist)
    assert [c["symbol"] for c in song["sections"][0]["chords"]][:5] == first_chords
    assert not any(c["symbol"] in {"E1", "A4", "A1"} for s in song["sections"] for c in s["chords"])
