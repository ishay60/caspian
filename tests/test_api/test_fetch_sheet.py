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


def test_a_song_that_opened_once_keeps_opening_when_the_site_blocks_us(tmp_path):
    fetch = AsyncMock(side_effect=[SHEET, _blocked()])
    with patch.object(api, "cache", DiskCache(tmp_path)), \
         patch.object(api.UltimateGuitarSource, "fetch", fetch):
        client = TestClient(api.app, raise_server_exceptions=False)
        first, second = _get(client), _get(client)
    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["analysis"]["title"] == "Y"
