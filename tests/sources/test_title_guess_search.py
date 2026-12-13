"""Live bug (2026-12-13): "So What Miles Davis" listed David Guetta and other
"What"/"David" songs; Ultimate Guitar searches titles, and "Miles Davis So What"
or "So What" alone does find the song.
"""

from fastapi.testclient import TestClient

from caspian import api
from caspian.sources.base import SearchResult, title_guesses


def r(title, artist, kind="chords"):
    return SearchResult(source="ultimate_guitar", title=title, artist=artist,
                        url=f"https://x/{title}/{artist}/{kind}", kind=kind)


def test_title_guesses_cut_words_from_either_end():
    assert title_guesses("So What Miles Davis") == [
        "So What Miles", "So What", "What Miles Davis", "Miles Davis"]
    assert title_guesses("let it be") == ["let it", "it be"]
    assert title_guesses("yesterday") == []
    assert title_guesses("hey jude") == []


def _fake_ug(monkeypatch, answers):
    asked = []

    class FakeUG:
        def __init__(self):
            self.client = self

        async def aclose(self):
            pass

        async def search(self, text, limit=10):
            asked.append(text)
            return answers.get(text, [])

    monkeypatch.setattr(api, "UltimateGuitarSource", FakeUG)
    monkeypatch.setattr(api, "model_spellings", lambda text: _none())
    return asked


async def _none():
    return []


def test_a_song_typed_with_its_artist_is_found_by_its_title(monkeypatch):
    asked = _fake_ug(monkeypatch, {
        "So What Miles Davis": [r("Crazy What Love Can Do", "David Guetta")],
        "So What": [r("So What", "Pink"), r("So What", "Miles Davis", "tab")],
    })
    body = TestClient(api.app).get("/api/search-songs", params={"q": "So What Miles Davis", "source": "ug"}).json()
    assert "So What" in asked
    top = body["results"][0]
    assert (top["title"], top["artist"]) == ("So What", "Miles Davis")


def test_no_extra_searches_when_the_query_already_matches(monkeypatch):
    asked = _fake_ug(monkeypatch, {"let it be beatles": [r("Let It Be", "The Beatles")]})
    TestClient(api.app).get("/api/search-songs", params={"q": "let it be beatles", "source": "ug"})
    assert asked[0] == "let it be beatles"
    assert "let it be" not in asked


def test_latin_title_guesses_skip_tab4u(monkeypatch):
    _fake_ug(monkeypatch, {"So What": [r("So What", "Miles Davis", "tab")]})
    tab4u_asked = []

    class FakeTab4u:
        def __init__(self):
            self.client = self

        async def aclose(self):
            pass

        async def search(self, text, limit=10):
            tab4u_asked.append(text)
            return []

    monkeypatch.setattr(api, "Tab4uSource", FakeTab4u)
    TestClient(api.app).get("/api/search-songs", params={"q": "So What Miles Davis Quintet", "source": "all"})
    assert "So What Miles Davis Quintet" in tab4u_asked
    assert not any(t in tab4u_asked for t in ("So What Miles Davis", "Miles Davis Quintet"))


def test_a_guitar_pro_file_does_not_stop_the_title_search(monkeypatch):
    # "Chão de Giz Zé Ramalho": UG's search found only its Guitar Pro file,
    # which is no card of its own, so nothing relevant was listed (live, 13 Dec 2026).
    asked = _fake_ug(monkeypatch, {
        "Chão de Giz Zé Ramalho": [r("Chão De Giz", "Zé Ramalho", "gp")],
        "Chão de Giz": [r("Chão De Giz", "Zé Ramalho")],
    })
    body = TestClient(api.app).get("/api/search-songs", params={"q": "Chão de Giz Zé Ramalho", "source": "ug"}).json()
    assert "Chão de Giz" in asked
    top = body["results"][0]
    assert (top["title"], top["kind"]) == ("Chão De Giz", "chords")


def test_a_tab_page_alone_does_not_stop_the_search_for_chords(monkeypatch):
    # "besame mucho consuelo velazquez": UG's search found only a tab page
    # with no chords; "besame mucho" alone finds chord sheets.
    asked = _fake_ug(monkeypatch, {
        "besame mucho consuelo velazquez": [r("Bésame Mucho", "Consuelo Velazquez", "tab")],
        "besame mucho": [r("Bésame Mucho", "Misc Traditional")],
    })
    body = TestClient(api.app).get(
        "/api/search-songs", params={"q": "besame mucho consuelo velazquez", "source": "ug"}).json()
    assert "besame mucho" in asked
    assert any(x["kind"] == "chords" and x["title"] == "Bésame Mucho" for x in body["results"])


def test_asking_for_a_tab_takes_the_tab_page_as_found(monkeypatch):
    asked = _fake_ug(monkeypatch, {"so what miles davis tab": [r("So What", "Miles Davis", "tab")]})
    TestClient(api.app).get("/api/search-songs", params={"q": "so what miles davis tab", "source": "ug"})
    assert "so what" not in asked and "so what miles" not in asked
