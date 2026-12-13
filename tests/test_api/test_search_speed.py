"""Search speed (roadmap card 'Performance', 13 Dec 2026).

A search asked Ultimate Guitar and then Tab4u one after the other, so it
always waited for both in turn (Tab4u alone takes 7-23 s from Fly). They
are now asked at the same time, and the response says how long each site
took (Server-Timing), so slow searches can be measured on the live site.
"""

import asyncio
import time
from unittest.mock import patch

from fastapi.testclient import TestClient

from caspian import api
from caspian.sources.base import SearchResult
from caspian.sources.cache import SearchCache

DELAY = 0.4


def _slow(site):
    async def search(self, query, limit=10):
        await asyncio.sleep(DELAY)
        return [SearchResult(title=query, artist="x", url=f"https://{site}/{query}", source=site)]
    return search


def _search(tmp_path, q):
    with patch.object(api, "search_cache", SearchCache(tmp_path)), \
         patch.object(api.UltimateGuitarSource, "search", _slow("tabs.ultimate-guitar.com")), \
         patch.object(api.Tab4uSource, "search", _slow("www.tab4u.com")), \
         patch.object(api, "model_spellings", _no_spellings):
        started = time.monotonic()
        r = TestClient(api.app).get("/api/search-songs", params={"q": q},
                                    headers={"Fly-Client-IP": "speed-test"})
        return r, time.monotonic() - started


async def _no_spellings(text):
    await asyncio.sleep(DELAY)
    return []


def test_both_sites_are_asked_at_the_same_time(tmp_path):
    r, took = _search(tmp_path, "יום שישי חזר")
    assert r.status_code == 200
    assert {x["source"] for x in r.json()["results"]} == {"tabs.ultimate-guitar.com", "www.tab4u.com"}
    assert took < 2 * DELAY  # one after the other would be at least 2 x DELAY


def test_a_latin_query_searches_its_hebrew_spelling_while_the_model_thinks(tmp_path):
    # Latin query: the query, the letter-by-letter Hebrew spelling and the spelling
    # model all run at once (the model's own spellings would come after it).
    r, took = _search(tmp_path, "yom shishi")
    assert r.status_code == 200
    assert took < 2 * DELAY


def test_the_response_says_how_long_each_site_took(tmp_path):
    r, _ = _search(tmp_path, "יום שישי חזר")
    timing = r.headers["server-timing"]
    assert "ug;dur=" in timing and "tab4u;dur=" in timing
