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
FREE_ENV = ("GROQ_API_KEY", "GROQ_MODEL", "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_MODEL")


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
        assert [s["name"] for s in sections] == ["פזמון", "קטע 3", "קטע 4"]
        assert sections[2]["repeats"] == "פזמון"
        assert "same_as" not in build_user_prompt(a)

    def test_english_unnamed_section(self):
        a = {"title": "Let It Be", "sections": [{"name": "", "chords": [{"symbol": "C"}]}]}
        assert compact_analysis(a)["sections"][0]["name"] == "Section 1"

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
        assert "קדנצה מדומה" in llm_analysis.SYSTEM_PROMPT
        assert "נקודת עוגב" in llm_analysis.SYSTEM_PROMPT


class TestFreeProviders:
    def test_none_configured(self):
        assert get_free_llm_providers() == []

    def test_groq_then_cloudflare(self, monkeypatch):
        monkeypatch.setenv("GROQ_API_KEY", "g")
        monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acc")
        monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "cf")
        p = get_free_llm_providers()
        assert [x["name"] for x in p] == ["groq", "cloudflare"]
        assert p[0]["base_url"] == "https://api.groq.com/openai/v1"
        assert p[0]["model"] == "openai/gpt-oss-120b"
        assert p[1]["base_url"] == "https://api.cloudflare.com/client/v4/accounts/acc/ai/v1"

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
