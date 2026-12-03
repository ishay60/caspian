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
        assert any(s.get("same_as") for s in digest["sections"])

    def test_chord_carries_roman_and_borrowing(self):
        chord = {
            "symbol": "Gm7b5", "roman_numeral": "#viø7", "is_diatonic": False,
            "interpretations": [{"detail": "Borrowed from Bb Melodic Minor"}],
            "secondary_dominant": None, "deceptive_resolution": None,
        }
        digest = compact_analysis({"key": {}, "sections": [{"name": "v", "chords": [chord]}]})
        assert digest["sections"][0]["chords"] == ["Gm7b5=#viø7 (Borrowed from Bb Melodic Minor)"]

    def test_drops_repeated_progressions_keeps_pedal_points(self):
        section = {"name": "v", "chords": [], "patterns": [
            {"type": "repeated_progression", "detail": "Repeated: Am → D"},
            {"type": "pedal_point", "detail": "Pedal A"},
        ]}
        digest = compact_analysis({"sections": [section]})
        assert digest["sections"][0]["patterns"] == ["Pedal A"]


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
