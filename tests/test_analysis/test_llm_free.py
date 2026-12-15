"""Free LLM providers and the compact prompt (thread 2026-12-03: free tiers
cap tokens per minute, and the full analysis JSON was 50k-130k tokens)."""

from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from caspian import api
from caspian.analysis import llm_analysis
from caspian.analysis.llm_analysis import (
    build_user_prompt,
    compact_analysis,
    generate_llm_analysis,
    get_free_llm_providers,
)

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
FREE_ENV = ("GROQ_API_KEY", "GROQ_MODEL", "GROQ_FALLBACK_MODEL", "GROQ_REASONING_EFFORT", "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_MODEL")


@pytest.fixture(autouse=True)
def no_free_env(monkeypatch):
    for k in FREE_ENV + ("CASPIAN_LLM_PROVIDER",):
        monkeypatch.delenv(k, raising=False)


def analyze(name):
    text = (EXAMPLES / name).read_text()
    return TestClient(api.app).post("/api/analyze", json={"text": text}).json()


class TestCompactPrompt:
    @pytest.mark.parametrize("name", ["ohev_otach.txt", "yom_shishi.txt", "let_it_be.cho"])
    def test_prompt_is_much_smaller(self, name):
        full = analyze(name)
        prompt = build_user_prompt(full)
        # ~4 chars a token; Groq's free gpt-oss-120b allows 8K tokens a minute.
        assert len(prompt) < 24_000, len(prompt)

    def test_repeated_section_points_to_the_first(self):
        digest = compact_analysis(analyze("yom_shishi.txt"))
        verses = [s for s in digest["sections"] if s["name"] == "verse"]
        assert "chords" in verses[0]
        assert any(s.get("repeats") for s in digest["sections"])

    def test_chord_carries_roman_and_borrowing(self):
        chord = {
            "symbol": "Gm7b5", "roman_numeral": "#viø7", "is_diatonic": False,
            "interpretations": [{"detail": "Borrowed from Bb Melodic Minor"}],
            "secondary_dominant": None, "deceptive_resolution": None,
        }
        digest = compact_analysis({"key": {}, "sections": [{"name": "v", "chords": [chord]}]})
        assert digest["sections"][0]["chords"] == ["Gm7b5=#viø7 (Borrowed from Bb Melodic Minor)"]

    def test_drops_repeated_progressions_keeps_pedal_points(self):
        section = {"name": "v", "chords": [{"symbol": "A", "roman_numeral": "I"}], "patterns": [
            {"type": "repeated_progression", "detail": "Repeated: Am → D"},
            {"type": "pedal_point", "detail": "Pedal on C (positions 17-19)"},
        ]}
        digest = compact_analysis({"sections": [section]})
        # Chord positions meant nothing to readers when the model repeated them.
        assert digest["sections"][0]["patterns"] == ["Pedal on C"]


class TestWriteUpWording:
    """Thread 2026-12-13: Groq's write-up leaked field names, called D/F#→Em7 a
    deceptive cadence and named chromatic mediants without their pair."""

    def test_unnamed_and_empty_sections(self):
        a = {"title": "אהבתיה", "artist": "שלמה ארצי", "sections": [
            {"name": "פזמון", "chords": [{"symbol": "G", "roman_numeral": "I"}]},
            {"name": "", "chords": []},
            {"name": "", "chords": [{"symbol": "C", "roman_numeral": "IV"}]},
            {"name": "", "chords": [{"symbol": "G", "roman_numeral": "I"}]},
        ]}
        sections = compact_analysis(a)["sections"]
        # Named as the page names them: unnamed blocks with chords count 1, 2, ...
        assert [s["name"] for s in sections] == ["פזמון", "חלק 1", "חלק 2"]
        assert sections[2]["repeats"] == "פזמון"
        assert "same_as" not in build_user_prompt(a)

    def test_english_unnamed_section(self):
        a = {"title": "Let It Be", "sections": [{"name": "", "chords": [{"symbol": "C"}]}]}
        assert compact_analysis(a)["sections"][0]["name"] == "Part 1"

    def test_split_section_names(self):
        a = {"title": "x", "sections": [
            {"name": "Verse", "chords": [{"symbol": "C"}]},
            {"name": "section_2", "chords": [{"symbol": "D"}]},
        ]}
        assert [s["name"] for s in compact_analysis(a)["sections"]] == ["Verse", "Part 1"]

    def test_inverted_dominant_is_not_deceptive(self):
        d_over_f_sharp = {
            "symbol": "D/F#", "roman_numeral": "V", "is_diatonic": True, "is_inverted": True,
            "deceptive_resolution": "Deceptive: D/F# expected → G, got → Em7",
        }
        b7 = {
            "symbol": "B7", "roman_numeral": "III7", "is_diatonic": True, "is_inverted": False,
            "secondary_dominant": "V7/vi",
            "deceptive_resolution": "Deceptive: B7 expected → E, got → Cadd9",
        }
        chords = compact_analysis({"sections": [{"name": "v", "chords": [d_over_f_sharp, b7]}]})[
            "sections"][0]["chords"]
        assert chords[0] == "D/F#=V"
        assert "Deceptive" in chords[1]

    def test_chromatic_mediant_names_its_pair(self):
        g = {"symbol": "G", "roman_numeral": "VII", "is_diatonic": True, "interpretations": [
            {"type": "chromatic_mediant", "detail": "Chromatic mediant of E7: roots a minor third apart, sharing only B"},
        ]}
        chords = compact_analysis({"sections": [{"name": "v", "chords": [g]}]})["sections"][0]["chords"]
        assert chords == ["G=VII (chromatic mediant of E7)"]

    def test_descending_run_spelled_with_flats(self):
        section = {"name": "v", "chords": [{"symbol": "C"}], "chromatic_runs": [
            {"direction": "descending", "notes": ["A#", "A", "G#", "G"]},
            {"direction": "ascending", "notes": ["D", "Eb"]},
        ]}
        runs = compact_analysis({"sections": [section]})["sections"][0]["chromatic_bass_runs"]
        assert runs == ["descending Bb-A-Ab-G", "ascending D-D#"]

    def test_run_keeps_notes_of_the_key(self):
        g_major = {"scale_pitches": [7, 9, 11, 0, 2, 4, 6]}
        section = {"name": "v", "key": g_major, "chords": [{"symbol": "G"}],
                   "chromatic_runs": [{"direction": "descending", "notes": ["G", "F#"]}]}
        runs = compact_analysis({"sections": [section]})["sections"][0]["chromatic_bass_runs"]
        assert runs == ["descending G-F#"]

    def test_prompt_asks_for_hebrew_terms(self):
        assert "קדנצה מטעה" in llm_analysis.SYSTEM_PROMPT
        assert "נקודת עוגב" in llm_analysis.SYSTEM_PROMPT


class TestFreeProviders:
    def test_none_configured(self):
        assert get_free_llm_providers() == []

    def test_groq_then_cloudflare(self, monkeypatch):
        monkeypatch.setenv("GROQ_API_KEY", "g")
        monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acc")
        monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "cf")
        p = get_free_llm_providers()
        assert [x["name"] for x in p] == ["groq", "groq-fallback", "cloudflare"]
        assert p[0]["base_url"] == "https://api.groq.com/openai/v1"
        assert p[0]["model"] == "openai/gpt-oss-120b"
        assert p[1]["model"] == "openai/gpt-oss-20b"
        assert p[2]["base_url"] == "https://api.cloudflare.com/client/v4/accounts/acc/ai/v1"

    def test_fallback_can_be_turned_off(self, monkeypatch):
        monkeypatch.setenv("GROQ_API_KEY", "g")
        monkeypatch.setenv("GROQ_FALLBACK_MODEL", "off")
        assert [x["name"] for x in get_free_llm_providers()] == ["groq"]

    @pytest.mark.anyio
    async def test_fallback_model_only_after_main_model_is_over_its_limit(self, monkeypatch):
        class Limited(Exception):
            status_code = 429

        monkeypatch.setenv("GROQ_API_KEY", "g")
        ok = '{"sections": [{"name": "v", "narrative": "n"}], "overall_summary": "ok"}'
        day = Limited("Rate limit reached for model `openai/gpt-oss-120b` on tokens per day (TPD): "
                      "Limit 200000, Used 199000, Requested 3000. Please try again in 7m12.5s.")
        call = AsyncMock(side_effect=[day, ok])
        monkeypatch.setattr(llm_analysis, "_call_openai", call)
        out = await generate_llm_analysis({"sections": []}, use_free=True)
        assert out["overall_summary"] == "ok"
        assert [c.kwargs["model"] for c in call.call_args_list] == ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]

        # A plain outage of the main model does not spend the fallback's quota.
        call = AsyncMock(side_effect=RuntimeError("500"))
        monkeypatch.setattr(llm_analysis, "_call_openai", call)
        with pytest.raises(RuntimeError):
            await generate_llm_analysis({"title": "Down", "sections": []}, use_free=True)
        assert call.call_count == 1

    @pytest.mark.anyio
    async def test_busy_says_which_limit(self, monkeypatch):
        class Limited(Exception):
            status_code = 429

        monkeypatch.setenv("GROQ_API_KEY", "g")
        day = Limited("on tokens per day (TPD): Limit 200000. Please try again in 7m12.5s.")
        monkeypatch.setattr(llm_analysis, "_call_openai", AsyncMock(side_effect=day))
        with pytest.raises(llm_analysis.LLMBusyError) as err:
            await generate_llm_analysis({"sections": []}, use_free=True)
        assert err.value.limit == "TPD" and err.value.retry_in == pytest.approx(432.5)

    @pytest.mark.anyio
    async def test_same_song_is_written_once(self, monkeypatch):
        monkeypatch.setenv("GROQ_API_KEY", "g")
        ok = '{"sections": [{"name": "v", "narrative": "n"}], "overall_summary": "ok"}'
        call = AsyncMock(return_value=ok)
        monkeypatch.setattr(llm_analysis, "_call_openai", call)
        song = {"title": "T", "sections": [{"name": "v", "chords": []}]}
        first = await generate_llm_analysis(song, use_free=True)
        second = await generate_llm_analysis(song, use_free=True)
        assert call.call_count == 1
        assert first["cached"] is False and second["cached"] is True
        assert first["overall_summary"] == second["overall_summary"]
        assert second["model"] == "openai/gpt-oss-120b"
        await generate_llm_analysis({**song, "title": "Other"}, use_free=True)
        assert call.call_count == 2

    def test_answer_language_follows_title_and_artist(self):
        assert "in English" in build_user_prompt({"title": "Let It Be", "artist": "The Beatles", "sections": []})
        assert "in Hebrew" in build_user_prompt({"title": "יושב על הגדר", "sections": []})
        untitled = build_user_prompt({"sections": []})
        assert "in English" not in untitled and "in Hebrew" not in untitled

    @pytest.mark.anyio
    async def test_unparsed_answer_is_not_cached(self, monkeypatch):
        monkeypatch.setenv("GROQ_API_KEY", "g")
        call = AsyncMock(return_value="sorry, plain text")
        monkeypatch.setattr(llm_analysis, "_call_openai", call)
        await generate_llm_analysis({"sections": []}, use_free=True)
        await generate_llm_analysis({"sections": []}, use_free=True)
        assert call.call_count == 2

    def test_cloudflare_needs_both_values(self, monkeypatch):
        monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "cf")
        assert get_free_llm_providers() == []

    @pytest.mark.anyio
    async def test_falls_back_when_groq_fails(self, monkeypatch):
        monkeypatch.setenv("GROQ_API_KEY", "g")
        monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acc")
        monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "cf")
        call = AsyncMock(side_effect=[RuntimeError("429"), '{"sections": [], "overall_summary": "ok"}'])
        monkeypatch.setattr(llm_analysis, "_call_openai", call)
        out = await generate_llm_analysis({"sections": []}, use_free=True)
        assert out["overall_summary"] == "ok"
        assert call.call_args.kwargs["model"] == "@cf/google/gemma-4-26b-a4b-it"

    @pytest.mark.anyio
    async def test_all_fail_raises(self, monkeypatch):
        monkeypatch.setenv("GROQ_API_KEY", "g")
        monkeypatch.setattr(llm_analysis, "_call_openai", AsyncMock(side_effect=RuntimeError("down")))
        with pytest.raises(RuntimeError, match="groq: down"):
            await generate_llm_analysis({"sections": []}, use_free=True)

    @pytest.mark.anyio
    async def test_server_paid_key_used_when_not_free(self, monkeypatch):
        monkeypatch.setenv("GROQ_API_KEY", "g")
        monkeypatch.setenv("CASPIAN_LLM_PROVIDER", "openai")
        monkeypatch.setenv("OPENAI_API_KEY", "paid")
        call = AsyncMock(return_value='{"sections": [], "overall_summary": "ok"}')
        monkeypatch.setattr(llm_analysis, "_call_openai", call)
        await generate_llm_analysis({"sections": []})
        assert call.call_args.args[0] == "paid"


class TestEndpoint:
    @pytest.fixture
    def client(self, monkeypatch):
        monkeypatch.setenv("GROQ_API_KEY", "g")
        monkeypatch.setattr(api, "_free_narratives", api.FreeNarrativeQuota(2))
        monkeypatch.setattr(api, "generate_llm_analysis", AsyncMock(return_value={"sections": [], "overall_summary": "ok"}))
        return TestClient(api.app)

    def body(self):
        return TestClient(api.app).post("/api/analyze", json={"text": "[verse]\nC G Am F"}).json()

    def test_status(self, client):
        assert client.get("/api/llm-status").json() == {"free_available": True, "free_per_day": 2}

    def test_signed_out_gets_free_narrative_then_cap(self, client):
        body = self.body()
        assert client.post("/api/llm-analyze", json=body).status_code == 200
        assert api.generate_llm_analysis.call_args.kwargs["use_free"] is True
        assert client.post("/api/llm-analyze", json=body).status_code == 200
        r = client.post("/api/llm-analyze", json=body)
        assert r.status_code == 429
        assert "free narratives" in r.json()["detail"]

    def test_cached_writeup_does_not_use_up_the_quota(self, client, monkeypatch):
        body = self.body()
        cached = {"sections": [], "overall_summary": "ok", "model": "openai/gpt-oss-120b", "cached": True}
        monkeypatch.setattr(api, "generate_llm_analysis", AsyncMock(return_value=cached))
        for _ in range(4):
            r = client.post("/api/llm-analyze", json=body)
            assert r.status_code == 200
        assert r.json()["cached"] is True and r.json()["model"] == "openai/gpt-oss-120b"

    def test_busy_reports_the_limit(self, client, monkeypatch):
        busy = llm_analysis.LLMBusyError("x", limit="TPD", retry_in=432.5)
        monkeypatch.setattr(api, "generate_llm_analysis", AsyncMock(side_effect=busy))
        r = client.post("/api/llm-analyze", json=self.body())
        assert r.status_code == 503
        assert r.json()["detail"] == {"code": "llm_busy", "limit": "TPD", "retry_in": 432.5}

    def test_failure_does_not_use_up_the_quota(self, client, monkeypatch):
        body = self.body()
        monkeypatch.setattr(api, "generate_llm_analysis", AsyncMock(side_effect=RuntimeError("down")))
        for _ in range(3):
            assert client.post("/api/llm-analyze", json=body).status_code == 502
        monkeypatch.setattr(api, "generate_llm_analysis", AsyncMock(return_value={"sections": [], "overall_summary": "ok"}))
        assert client.post("/api/llm-analyze", json=body).status_code == 200

    def test_own_key_skips_the_cap(self, client):
        body = self.body()
        for _ in range(3):
            r = client.post("/api/llm-analyze", json=body, headers={"x-openai-api-key": "mine"})
            assert r.status_code == 200
        assert api.generate_llm_analysis.call_args.kwargs["use_free"] is False


# --- Hebrew wording (live write-up of אין לי ארץ אחרת, 13 Dec 2026) ---

from caspian.analysis.llm_analysis import SYSTEM_PROMPT, compact_analysis, tidy_hebrew  # noqa: E402


def _key(root, mode):
    return {"root_name": root, "mode": mode}


def test_keys_reach_the_model_as_letters():
    # Given "לה מינור", the model wrote "רה מינור" for an A-minor song (live,
    # 13 Dec 2026). It reads letters; tidy_hebrew writes the Hebrew name.
    song = {
        "title": "אין לי ארץ אחרת", "artist": "גלי עטרי", "key": _key("D", "natural_minor"),
        "sections": [{
            "name": "פזמון", "key": _key("D", "major"), "chords": [{"symbol": "D"}],
            "key_change": {"from_key": _key("D", "natural_minor"), "to_key": _key("D", "major"), "relation": "parallel"},
        }, {"name": "גשר", "key": _key("Bb", "major"), "chords": [{"symbol": "Bb"}]}],
    }
    out = compact_analysis(song)
    assert out["key"] == "D minor"
    chorus, bridge = out["sections"]
    assert chorus["key"] == "D major"
    assert chorus["key_change"].startswith("from D minor to D major (אותה טוניקה")
    assert bridge["key"] == "Bb major"


def test_tidy_hebrew_names_keys_in_hebrew():
    assert tidy_hebrew("השיר ב‑A מינור, הפזמון בלה מינור") == "השיר בלה מינור, הפזמון בלה מינור"
    assert tidy_hebrew("ב‑F# מינור ואז Bb מז'ור") == "בפה דיאז מינור ואז סי במול מז'ור"
    assert tidy_hebrew("נפתח במינור טבעי של D") == "נפתח ברה מינור"
    assert tidy_hebrew("A מינור טבעי") == "לה מינור"
    assert tidy_hebrew("Am ו‑Dm") == "Am ו‑Dm"


def test_tidy_hebrew_names_the_chromatic_mediant():
    # Live, 13 Dec 2026, שיר לשלום and יום שישי חזר.
    assert tidy_hebrew("האקורד הכרומטי המדינט (E7)") == "האקורד ששורשו במרחק טרצה (E7)"
    assert tidy_hebrew("המדיאנטים הכרומטיים (E ביחס ל‑C)") == "האקורדים ששורשם במרחק טרצה (E ביחס ל‑C)"
    assert tidy_hebrew("מוסיף אקורד מדיאנט כרומטי E") == "מוסיף אקורד ששורשו במרחק טרצה E"
    # Live, 13 Dec 18:40 UTC, יום שישי חזר.
    assert tidy_hebrew("האקורדים הכרומטיים ממדיים (E כמקשר של C)") == "האקורדים ששורשם במרחק טרצה (E כמקשר של C)"
    assert tidy_hebrew("קוונטות יורדות") == "קווינטות יורדות"
    assert tidy_hebrew("הקאדנציות העיקריות") == "הקדנצות העיקריות"
    assert tidy_hebrew("ו‑ריצה בתחתית של E‑F") == "וקו כרומטי בבס של E‑F"
    # Live, 13 Dec 19:05 UTC, הללויה.
    assert tidy_hebrew("מהסולם המינורי (פרגיאן, דוריאן)") == "מהסולם המינורי (פריגי, דורי)"
    assert tidy_hebrew("מודולציות בין ארבעה מפתחות") == "מודולציות בין ארבעה סולמות"
    assert tidy_hebrew("וב‑line clichés מוסיף") == "וקווים כרומטיים מעל צליל קבוע מוסיף"
    assert "backdoor" not in tidy_hebrew("וב‑backdoor dominant, מה")
    # Live, 13 Dec 19:15 UTC, הללויה again.
    assert "back" not in tidy_hebrew("בעוד שה‑back‑door dominant (Gb7) מעניק")
    assert tidy_hebrew("מודולציות למפתחות סמוכים") == "מודולציות לסולמות סמוכים"
    assert tidy_hebrew("במפתח של A") == "בסולם של A"
    assert tidy_hebrew("מהמודוסים הפירי והדוריאני") == "מהמודוסים הפריגי והדורי"
    assert tidy_hebrew("והבס הקרומטי") == "והבס הכרומטי"
    assert tidy_hebrew("קווי הקו הכרומטיים") == "קווים הכרומטיים"


def test_english_song_keeps_english_key_names():
    song = {"title": "Hey Jude", "artist": "The Beatles", "key": _key("F", "major"), "sections": []}
    assert compact_analysis(song)["key"] == "F major"


def test_tidy_hebrew_fixes_the_models_slips():
    assert tidy_hebrew("G (IV, אקורד שאול מה‑Dorian)") == "G (IV, אקורד שאול מהמודוס הדורי)"
    assert tidy_hebrew("הקדנצאות האותנטיות") == "הקדנצות האותנטיות"
    assert tidy_hebrew("הקידמה עוברת מ-Dm") == "ההתקדמות עוברת מ-Dm"
    assert tidy_hebrew("האפקט המלטולי") == "האפקט המלנכולי"
    # Live, 13 Dec 17:05 UTC: "אקורד G (IV משאול)", "משאולים מהמודוס הדורי".
    assert tidy_hebrew("אקורד G (IV משאול)") == "אקורד G (IV שאול)"
    assert tidy_hebrew("G ו‑Gm משאולים מהמודוס") == "G ו‑Gm שאולים מהמודוס"
    # Live, 13 Dec 17:15 UTC.
    assert tidy_hebrew("האקורד G המשאול מהמודוס הדורי") == "האקורד G השאול מהמודוס הדורי"
    assert tidy_hebrew("וקנדצה פלגאלית") == "וקדנצה פלגאלית"
    # Live, 13 Dec 18:20 UTC, on שיר לשלום.
    assert tidy_hebrew("השיר כולו ב‑A מינור") == "השיר כולו בלה מינור"
    assert tidy_hebrew("עובר ל‑F# מינור ואז ל‑Bb מז'ור") == "עובר לפה דיאז מינור ואז לסי במול מז'ור"
    assert tidy_hebrew("E7 שמסומן כאקורד כרומטי מדנט של C.") == "E7 שמסומן כאקורד ששורשו במרחק טרצה מ‑C."
    assert tidy_hebrew("כולל וי‑סעקונדרי (B7, A7)") == "כולל דומיננטות שניוניות (B7, A7)"
    assert tidy_hebrew("קו הבס הפדלי על A") == "נקודת העוגב על A"
    assert tidy_hebrew("הקדנצית V7–i") == "הקדנצה V7–i"
    assert tidy_hebrew("נעה בחמישה שלמים יורדים") == "נעה בקווינטות יורדות"
    assert tidy_hebrew("הסולם הוא D מינור") == "הסולם הוא רה מינור"
    # Chords stay chords.
    assert tidy_hebrew("Am – Dm – E7") == "Am – Dm – E7"
    # Chord symbols are left alone.
    assert tidy_hebrew("Dm – Gm – A4") == "Dm – Gm – A4"


def test_prompt_gives_the_hebrew_terms():
    assert "Gm in D minor) is not borrowed" in SYSTEM_PROMPT
    for term in ("מהלך אקורדים", "סולם מקביל", "אקורד ציר", "דורי", "קדנצות"):
        assert term in SYSTEM_PROMPT


def test_refused_key_turns_the_free_writeup_off(monkeypatch):
    """Groq key revoked (14 Dec 2026): after one 401 the free write-up reports
    itself off, so the page asks for the visitor's own key, and nothing about
    the provider's error reaches the visitor."""
    import asyncio

    class Refused(Exception):
        status_code = 401

    calls = []

    async def refuse(*a, **k):
        calls.append(1)
        raise Refused("Invalid API Key")

    monkeypatch.setenv("GROQ_API_KEY", "revoked-test-key")
    monkeypatch.setattr(llm_analysis, "_key_refused_at", {})
    monkeypatch.setattr(llm_analysis, "_call_openai", refuse)
    assert [p["name"] for p in get_free_llm_providers()] == ["groq", "groq-fallback"]
    with pytest.raises(RuntimeError):
        asyncio.run(llm_analysis._generate_free("p"))
    assert len(calls) == 1
    assert get_free_llm_providers() == []
    client = TestClient(api.app)
    assert client.get("/api/llm-status").json()["free_available"] is False
    r = client.post("/api/llm-analyze", json=analyze("let_it_be.cho"))
    assert r.status_code == 403 and "revoked" not in r.text and "Invalid API Key" not in r.text
