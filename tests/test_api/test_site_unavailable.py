"""Live, 13 Dec 2026 ~23:35-23:50 UTC: new Ultimate Guitar searches from the
server came back empty and the app said "No results found" as if UG had no such
song. A failing site is now named, rested for a minute, and never cached as empty.
"""

import httpx
from fastapi.testclient import TestClient

from caspian import api
from caspian.sources.base import SearchResult


def _r(title, artist, source="tab4u"):
    return SearchResult(source=source, title=title, artist=artist, url=f"https://x/{source}/{title}", kind="chords")


def _fake_sites(monkeypatch, ug, tab4u):
    calls = {"ug": 0, "tab4u": 0}

    def make(site, answer):
        class Fake:
            def __init__(self):
                self.client = self

            async def aclose(self):
                pass

            async def search(self, text, limit=10):
                calls[site] += 1
                return answer(text)
        return Fake

    monkeypatch.setattr(api, "UltimateGuitarSource", make("ug", ug))
    monkeypatch.setattr(api, "Tab4uSource", make("tab4u", tab4u))

    async def none(text):
        return []
    monkeypatch.setattr(api, "model_spellings", none)
    return calls


def _blocked(text):
    request = httpx.Request("GET", "https://www.ultimate-guitar.com/search.php")
    raise httpx.HTTPStatusError("403", request=request, response=httpx.Response(403, request=request))


def test_a_failing_site_is_named_and_the_other_sites_results_still_shown(monkeypatch):
    _fake_sites(monkeypatch, _blocked, lambda t: [_r("שבט אחים ואחיות", "עידן רייכל")])
    body = TestClient(api.app).get("/api/search-songs", params={"q": "שבט אחים ואחיות"}).json()
    assert body["unavailable"] == ["ug"]
    assert [r["title"] for r in body["results"]] == ["שבט אחים ואחיות"]


def test_a_failing_site_rests_instead_of_being_asked_again_and_again(monkeypatch):
    calls = _fake_sites(monkeypatch, _blocked, lambda t: [])
    client = TestClient(api.app)
    first = client.get("/api/search-songs", params={"q": "ho hey lumineers", "source": "ug"}).json()
    asked = calls["ug"]
    second = client.get("/api/search-songs", params={"q": "riptide vance joy", "source": "ug"}).json()
    assert first["unavailable"] == second["unavailable"] == ["ug"]
    assert calls["ug"] == asked  # the second search didn't ask UG at all


def test_an_empty_answer_is_not_kept_in_the_cache(monkeypatch):
    found = {"n": 0}

    def ug(text):
        found["n"] += 1
        return [] if found["n"] == 1 else [_r("Asturias", "Isaac Albeniz", "ultimate_guitar")]
    _fake_sites(monkeypatch, ug, lambda t: [])
    client = TestClient(api.app)
    client.get("/api/search-songs", params={"q": "asturias", "source": "ug"})
    body = client.get("/api/search-songs", params={"q": "asturias", "source": "ug"}).json()
    assert [r["title"] for r in body["results"]] == ["Asturias"]


def test_ug_marks_a_search_partial_when_some_kinds_fail(monkeypatch):
    import asyncio
    from caspian.sources.ultimate_guitar import UltimateGuitarSource

    async def page(self, value, kind, limit):
        if kind == "300":
            return []  # UG's 404: nothing of this kind
        raise httpx.ConnectError("blocked")
    monkeypatch.setattr(UltimateGuitarSource, "_search_page", page)
    src = UltimateGuitarSource()
    assert asyncio.run(src.search("asturias")) == []
    assert src.partial is True


def test_a_partial_answer_with_results_is_shown_and_kept(monkeypatch):
    calls = []

    class PartialUG:
        def __init__(self):
            self.client = self
            self.partial = True

        async def aclose(self):
            pass

        async def search(self, text, limit=10):
            calls.append(text)
            return [_r("Lagrima", "Francisco Tárrega", "ultimate_guitar")]
    monkeypatch.setattr(api, "UltimateGuitarSource", PartialUG)
    client = TestClient(api.app)
    first = client.get("/api/search-songs", params={"q": "lagrima", "source": "ug"}).json()
    client.get("/api/search-songs", params={"q": "lagrima", "source": "ug"})
    assert first["unavailable"] == []
    assert calls.count("lagrima") == 1  # the second search was answered from the cache
