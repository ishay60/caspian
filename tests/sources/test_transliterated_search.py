"""Live bug (2026-12-13): searching "ein li eretz acheret" (אין לי ארץ אחרת,
Gali Atari) listed "Always Late" by Matan Peretz. Tab4u and UG list Israeli
songs under Hebrew titles, so the Latin letters only matched a stray "eretz"
inside "Peretz". Checked on tab4u.com that day: the Latin query returns
Always Late / Moshcheini / Refaeinu, the Hebrew one returns the song first.
"""


import asyncio

import pytest
from fastapi.testclient import TestClient

from caspian import api
from caspian.sources.base import SearchResult, match_score, rank_results
from caspian.sources.transliterate import is_latin_query, sounds_like, to_hebrew


@pytest.mark.parametrize("typed, title", [
    ("ein li eretz acheret", "אין לי ארץ אחרת"),
    ("yerushalayim shel zahav", "ירושלים של זהב"),
    ("shir lashalom", "שיר לשלום"),
    ("halleluya", "הללויה"),
    ("lu yehi", "לו יהי"),
    ("erev shel shoshanim", "ערב של שושנים"),
    ("hayu leilot", "היו לילות"),
    ("ahava rishona", "אהבה ראשונה"),
    ("hi ani kvar lo tinok", "הי, אני כבר לא תינוק"),
    ("sof onat hatapuzim", "סוף עונת התפוזים"),
    ("yom shishi chazar", "יום שישי חזר"),
    ("prachim bakane", "פרחים בקנה"),
    ("rak bishvilo", "רק בשבילו"),
    ("tipat mazal", "טיפת מזל"),
    ("ani ve'ata", "אני ואתה"),
    ("hakol over habibi", "הכל עובר חביבי"),
    ("oseh shalom", "עושה שלום"),
    ("bein kodesh lechol", "בין קודש לחול"),
    ("halicha lekesariya", "הליכה לקיסריה"),
    ("Ein Li Eretz Acheret", "אין לי ארץ אחרת"),
])
def test_latin_spelling_names_the_hebrew_title(typed, title):
    assert sounds_like(typed, title) == 2


def test_hebrew_spelling_to_search_with():
    assert to_hebrew("ein li eretz acheret") == "אין לי ארץ אחרת"
    assert to_hebrew("shir lashalom") == "שיר לשלום"


@pytest.mark.parametrize("typed, title", [
    ("ein li eretz acheret", "מציאות אחרת"),
    ("ein li eretz acheret", "Always Late"),
    ("shir lashalom", "שיר אהבה"),
])
def test_other_songs_do_not_match(typed, title):
    assert sounds_like(typed, title) < 2


def test_only_latin_queries_are_read_as_hebrew():
    assert is_latin_query("ein li eretz")
    assert not is_latin_query("אין לי ארץ")
    assert not is_latin_query("1999")


def r(source, title, artist):
    return SearchResult(source=source, title=title, artist=artist, url=f"https://x/{source}/{title}")


# What tab4u.com listed on 2026-12-13 for the Latin query, then the Hebrew one.
LATIN_ANSWER = [
    r("tab4u", "Always Late", "Matan Peretz"),
    r("tab4u", "Moshcheini", "Zusha"),
    r("tab4u", "Refaeinu", "ליפא שמלצר"),
]
HEBREW_ANSWER = [
    r("tab4u", "אין לי ארץ אחרת", "גלי עטרי"),
    r("tab4u", "מציאות אחרת", "אייל גולן"),
    r("tab4u", "אחרת לא הייתי שר", "חנן יובל"),
]


def test_the_hebrew_song_ranks_first():
    top = rank_results("ein li eretz acheret", LATIN_ANSWER + HEBREW_ANSWER, limit=10)
    assert top[0].title == "אין לי ארץ אחרת"
    assert top[0].match == 2
    assert all(x.match == 0 for x in top[1:])


def test_english_titles_still_match_as_before():
    song = r("ultimate_guitar", "Let It Be", "The Beatles")
    assert match_score("let it be", song) == 2
    assert match_score("beatles", song) == 1


def _fake_sources(monkeypatch, answers):
    asked = []

    class FakeTab4u:
        def __init__(self):
            self.client = self

        async def aclose(self):
            pass

        async def search(self, text, limit=10):
            asked.append(text)
            return answers.get(text, [])

    monkeypatch.setattr(api, "Tab4uSource", FakeTab4u)
    return asked


def test_search_tries_the_hebrew_spelling_when_nothing_matches(monkeypatch):
    asked = _fake_sources(monkeypatch, {
        "ein li eretz acheret": LATIN_ANSWER,
        "אין לי ארץ אחרת": HEBREW_ANSWER,
    })
    body = TestClient(api.app).get("/api/search-songs", params={"q": "ein li eretz acheret", "source": "tab4u"}).json()
    assert asked == ["ein li eretz acheret", "אין לי ארץ אחרת"]
    assert body["results"][0]["title"] == "אין לי ארץ אחרת"
    assert body["results"][0]["match"] == 2


def test_hebrew_results_are_left_out_when_the_latin_query_matches(monkeypatch):
    # The Hebrew spelling is searched at the same time (Tab4u is slow from Fly),
    # but an English title that matches keeps its list as it was.
    _fake_sources(monkeypatch, {
        "let it be": [r("tab4u", "Let It Be", "The Beatles")],
        "לת אית בה": [r("tab4u", "אהבה בעיר", "x")],
    })
    body = TestClient(api.app).get("/api/search-songs", params={"q": "let it be", "source": "tab4u"}).json()
    assert [x["title"] for x in body["results"]] == ["Let It Be"]
    assert body["searched_as"] == []


def test_the_response_says_which_hebrew_spellings_were_searched(monkeypatch):
    _fake_sources(monkeypatch, {"אין לי ארץ אחרת": HEBREW_ANSWER})
    body = TestClient(api.app).get("/api/search-songs", params={"q": "ein li eretz acheret", "source": "tab4u"}).json()
    assert body["searched_as"] == ["אין לי ארץ אחרת"]


def test_a_search_is_answered_from_the_cache_the_second_time(monkeypatch):
    asked = _fake_sources(monkeypatch, {"אין לי ארץ אחרת": HEBREW_ANSWER})
    client = TestClient(api.app)
    first = client.get("/api/search-songs", params={"q": "אין לי ארץ אחרת", "source": "tab4u"}).json()
    second = client.get("/api/search-songs", params={"q": "אין  לי ארץ אחרת", "source": "tab4u"}).json()
    assert asked == ["אין לי ארץ אחרת"]
    assert first == {**second, "query": first["query"]}


def test_a_failed_search_is_not_kept(monkeypatch):
    asked = []

    class Failing:
        def __init__(self):
            self.client = self

        async def aclose(self):
            pass

        async def search(self, text, limit=10):
            asked.append(text)
            raise RuntimeError("site down")

    monkeypatch.setattr(api, "Tab4uSource", Failing)
    client = TestClient(api.app)
    client.get("/api/search-songs", params={"q": "שיר חדש", "source": "tab4u"})
    api._site_resting_until.clear()  # the site's rest after failing is over
    client.get("/api/search-songs", params={"q": "שיר חדש", "source": "tab4u"})
    assert asked == ["שיר חדש", "שיר חדש"]


def test_a_loose_match_still_tries_the_hebrew_spelling(monkeypatch):
    # Live 13 Dec 2026: Tab4u answered "ahava rishona" with אהבה ממבט ראשון
    # (a loose match), so אהבה ראשונה was never searched for. The rules spell
    # it אהבה רישונה, which tab4u.com doesn't find (checked that day); the
    # model's spelling does.
    asked = _fake_sources(monkeypatch, {
        "ahava rishona": [r("tab4u", "אהבה ממבט ראשון", "אריק איינשטיין")],
        "אהבה ראשונה": [r("tab4u", "אהבה ראשונה", "נדב חנציס"), r("tab4u", "אהבה ממבט ראשון", "אריק איינשטיין")],
        "אהבה רישונה": [r("tab4u", "אהבה ממבט ראשון", "אריק איינשטיין")],
    })

    async def spelled(text):
        return ["אהבה ראשונה"]

    monkeypatch.setattr(api, "model_spellings", spelled)
    body = TestClient(api.app).get("/api/search-songs", params={"q": "ahava rishona", "source": "tab4u"}).json()
    # The word table now spells it the same way, so it is searched once.
    assert sorted(asked) == sorted(["ahava rishona", "אהבה ראשונה"])
    titles = [x["title"] for x in body["results"]]
    assert titles[0] == "אהבה ראשונה"
    assert titles.count("אהבה ממבט ראשון") == 1  # found by every spelling, listed once
    assert body["results"][1]["versions"] == []


def test_without_a_model_the_rules_spell_it(monkeypatch):
    from caspian.sources import transliterate

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    transliterate._spelled.clear()
    assert asyncio.run(transliterate.model_spelling("ahava rishona")) is None


def test_model_spelling_keeps_only_hebrew_letters(monkeypatch):
    from types import SimpleNamespace

    from caspian.sources import transliterate

    class FakeClient:
        def __init__(self, **kw):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        async def create(self, **kw):
            assert kw["model"] in ("openai/gpt-oss-120b", "openai/gpt-oss-20b")
            msg = SimpleNamespace(content='"אַהֲבָה רִאשׁוֹנָה"')
            return SimpleNamespace(choices=[SimpleNamespace(message=msg, finish_reason="stop")])

    import sys
    # The openai package is an optional extra (installed on Fly, not in CI).
    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(AsyncOpenAI=FakeClient))
    monkeypatch.setenv("GROQ_API_KEY", "test")
    transliterate._spelled.clear()
    assert asyncio.run(transliterate.model_spelling("ahava rishona")) == "אהבה ראשונה"
    # Both models answered the same: searched once.
    assert asyncio.run(transliterate.model_spellings("ahava rishona")) == ["אהבה ראשונה"]
    transliterate._spelled.clear()


def test_and_is_written_on_the_next_word():
    assert to_hebrew("ani ve ata") == "אני ואתה"
    assert sounds_like("ani ve ata", "אני ואתה") == 2


def test_a_title_spelled_as_searched_ranks_first():
    # Live 13 Dec 2026: "ani ve ata" searched אני ואתה but listed Alanis Morissette
    # first, because no rule matched the title.
    results = [r("tab4u", "Head over feet", "Alanis Morissette"), r("tab4u", "אני ואתה", "אריק איינשטיין")]
    top = rank_results("ani ve ata", results, limit=5, spellings=("אני ואתה",))
    assert top[0].title == "אני ואתה" and top[0].match == 2


def test_common_words_spelled_from_the_table():
    # Missed live on 13 Dec 2026: the rules wrote רך בישבילו and הליחה לכסריה.
    from caspian.sources.transliterate import to_hebrew

    assert to_hebrew("rak bishvilo") == "רק בשבילו"
    assert to_hebrew("halicha lekesaria") == "הליכה לקיסריה"
    assert to_hebrew("shir lashalom") == "שיר לשלום"


def test_every_result_on_the_tab4u_page_is_read(monkeypatch):
    # "רק בשבילו" gives 442 loose matches on tab4u.com (13 Dec 2026): the exact
    # title must not be cut off by the request's limit before ranking.
    limits = []
    crowd = [r("tab4u", f"שיר רק {i}", "זמר") for i in range(30)] + [r("tab4u", "רק בשבילה", "אמן")]
    asked = _fake_sources(monkeypatch, {"רק בשבילה": crowd})
    original = api.Tab4uSource

    class Counting(original):
        async def search(self, text, limit=10):
            limits.append(limit)
            return (await super().search(text, limit))[:limit]

    monkeypatch.setattr(api, "Tab4uSource", Counting)
    body = TestClient(api.app).get("/api/search-songs", params={"q": "רק בשבילה", "source": "tab4u"}).json()
    assert asked == ["רק בשבילה"]  # no second search: a Tab4u search takes seconds from Fly
    assert set(limits) == {api.TAB4U_RESULTS}
    assert body["results"][0]["title"] == "רק בשבילה"


def test_title_typed_with_the_wrong_artist_comes_first():
    # Live sweep 13 Dec 2026: the songs exist on Tab4u under other artists.
    from caspian.sources.base import rank_results

    results = [r("tab4u", f"שיר {i} של ארצי", "שלמה ארצי") for i in range(5)] + [
        r("tab4u", "אגדת 21", "שלמה ארצי"),
        r("tab4u", "אגדת דשא", "אריק איינשטיין"),
    ]
    assert rank_results("אגדת דשא שלמה ארצי", results, 3)[0].title == "אגדת דשא"
    results = [r("tab4u", "באה מאהבה", "יהודית רביץ"), r("tab4u", "שיר אהבה בדואי", "דיויד ברוזה")]
    assert rank_results("שיר אהבה בדואי יהודית רביץ", results, 3)[0].title == "שיר אהבה בדואי"


def test_the_longer_title_wins_when_the_artist_is_wrong():
    # Live 13 Dec 2026, 23:15: Jane Bordeaux's "שיר אהבה" came before Broza's song.
    from caspian.sources.base import rank_results
    from caspian.sources.transliterate import to_hebrew

    results = [r("ug", "שיר אהבה", "Jane Bordeaux"), r("tab4u", "שיר אהבה בדואי", "דיויד ברוזה")]
    assert rank_results("שיר אהבה בדואי יהודית רביץ", results, 3)[0].title == "שיר אהבה בדואי"
    assert to_hebrew("ma avarech") == "מה אברך"
