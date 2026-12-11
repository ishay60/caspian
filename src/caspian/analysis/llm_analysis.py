"""On-demand LLM harmonic narrative generation."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

# Load .env from project root if present
_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"
if _ENV_FILE.exists():
    for line in _ENV_FILE.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())


class LLMNotConfiguredError(Exception):
    """Raised when no LLM provider is configured."""


SYSTEM_PROMPT = """\
You are a music theory expert specializing in Western tonal harmony and Israeli popular music.

You will receive the output of an algorithmic harmonic analysis of a song, in JSON format. \
The analysis includes roman numeral analysis, borrowed chords, secondary dominants, \
diminished chord interpretations, chromatic bass runs, deceptive resolutions, and patterns.

How to read the data and the terms to use (only where the data shows them):
- Each chord is symbol=roman:F, where F is its function: T tonic (at rest: I, vi, iii), \
S subdominant/predominant (moves away: ii, IV, and borrowed iv, bVI, bVII, minor v), \
D dominant (pulls home: V, vii°, secondary dominants).
- A section's "key" means it modulated; its numerals are in that key. "pivot" is a chord \
belonging to both keys at the seam (e.g. Gm: vi in Bb, ii in F). Name how the keys relate.
- "line_cliches": one voice moves by half steps while a note is held over changing chords \
(e.g. F–Am–Cm/Eb–D7: F, E, Eb, D over a held C). It adds motion and tension to static harmony.
- "chromatic mediant": chords whose roots are a third apart, same quality, sharing only one \
note (F and Ab, F and Db). It sounds bigger and more dramatic than a diatonic move.
- Borrowed chords are modal interchange: taken from the parallel minor or another mode, \
usually to darken the colour (iv in a major key).
- "key_areas": the section moves through keys, each reached by its own V7 or ii–V (a chord \
written "D7=bIII7>V7/G" is V7 in G there). "key_cycle": three of those keys a major third \
apart, the Coltrane changes of "Giant Steps"; they split the octave in three equal parts.
- "cadences": V–I authentic (strongest), IV–I plagal, iv–I minor plagal, ending on V half cadence.
Explain why each device matters to the listener, in plain words. Never invent a device \
the data doesn't show; the data has chords only, so say nothing specific about melody, \
voicings or instrumentation.

Your task is to synthesize this data into a readable musicological narrative. For each section, \
describe the harmonic language, notable progressions, and any emotional or stylistic implications. \
Then provide an overall summary covering the song's harmonic character, genre conventions, \
and songwriter style.

Respond in the same language as the song title and artist name. \
For Israeli songs, respond in Hebrew.

Respond with valid JSON only (no markdown fences, no extra text) in this exact format:
{
  "sections": [
    {"name": "<section name>", "narrative": "<narrative for this section>"}
  ],
  "overall_summary": "<overall harmonic narrative>"
}
"""


def get_llm_config() -> tuple[str, str] | None:
    """Read LLM provider config from environment.

    Returns (provider, api_key) or None if not configured.
    """
    provider = os.environ.get("CASPIAN_LLM_PROVIDER", "").lower().strip()
    if not provider:
        return None

    if provider == "claude":
        api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    elif provider == "openai":
        api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    else:
        return None

    if not api_key:
        return None

    return (provider, api_key)


# Free hosted models, tried in order. Both speak the OpenAI chat API.
# Groq: https://console.groq.com/docs/openai
# Cloudflare Workers AI: https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
DEFAULT_CLOUDFLARE_MODEL = "@cf/google/gemma-4-26b-a4b-it"


def get_free_llm_providers() -> list[dict[str, str]]:
    """Free providers configured on the server, in the order to try them."""
    providers = []
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    if groq_key:
        providers.append({
            "name": "groq",
            "base_url": "https://api.groq.com/openai/v1",
            "api_key": groq_key,
            "model": os.environ.get("GROQ_MODEL", "").strip() or DEFAULT_GROQ_MODEL,
        })
    cf_account = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    cf_token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
    if cf_account and cf_token:
        providers.append({
            "name": "cloudflare",
            "base_url": f"https://api.cloudflare.com/client/v4/accounts/{cf_account}/ai/v1",
            "api_key": cf_token,
            "model": os.environ.get("CLOUDFLARE_MODEL", "").strip() or DEFAULT_CLOUDFLARE_MODEL,
        })
    return providers


_FUNCTION_LETTER = {"tonic": "T", "subdominant": "S", "dominant": "D"}


def _chord_label(chord: dict[str, Any]) -> str:
    """One chord as `symbol=roman:F` (F = function), plus what makes it notable."""
    label = f"{chord.get('symbol', '?')}={chord.get('roman_numeral', '?')}"
    local = chord.get("local_key") or {}
    if chord.get("local_numeral") and local:
        label += f">{chord['local_numeral']}/{local.get('root_name')}"
    fn = _FUNCTION_LETTER.get(chord.get("harmonic_function") or "")
    if fn:
        label += f":{fn}"
    notes = []
    if chord.get("secondary_dominant"):
        notes.append(str(chord["secondary_dominant"]))
    if not chord.get("is_diatonic", True):
        # The key-area reading is already in the label (">V7/G").
        interps = [i for i in chord.get("interpretations") or [] if i.get("type") != "key_area"]
        if interps:
            notes.append(str(interps[0].get("detail", "")))
    if chord.get("deceptive_resolution"):
        notes.append(str(chord["deceptive_resolution"]))
    if any(i.get("type") == "chromatic_mediant" for i in chord.get("interpretations") or []):
        if not any("Chromatic mediant" in n for n in notes):
            notes.append("chromatic mediant")
    notes = list(dict.fromkeys(n for n in notes if n))
    return f"{label} ({'; '.join(notes)})" if notes else label


def compact_analysis(analysis_json: dict[str, Any]) -> dict[str, Any]:
    """Shrink the full analysis to what the model needs to write the narrative.

    The full response repeats every chord in `chords` and `bars`, with pitch
    lists, bass motion and hundreds of repeated-progression patterns; a long
    song came to over 100k tokens, more than free model tiers accept per
    minute. This keeps each chord's symbol, roman numeral and notable
    interpretation, the chromatic runs and pedal points, and folds a section
    that repeats an earlier one into a reference to it.
    """
    key = analysis_json.get("key") or {}
    out: dict[str, Any] = {
        "key": f"{key.get('root_name', '?')} {key.get('mode', '')}".strip(),
        "sections": [],
    }
    seen: dict[tuple[str, ...], str] = {}
    for section in analysis_json.get("sections") or []:
        name = section.get("name", "")
        chords = tuple(_chord_label(c) for c in section.get("chords") or [])
        if chords and chords in seen:
            out["sections"].append({"name": name, "same_as": seen[chords]})
            continue
        seen.setdefault(chords, name)
        entry: dict[str, Any] = {"name": name}
        skey = section.get("key") or {}
        if skey and (skey.get("root_name"), skey.get("mode")) != (key.get("root_name"), key.get("mode")):
            entry["key"] = f"{skey.get('root_name')} {skey.get('mode')}"
        kc = section.get("key_change")
        if kc:
            to = kc.get("to_key") or {}
            frm = kc.get("from_key") or {}
            change = f"from {frm.get('root_name')} {frm.get('mode')} to {to.get('root_name')} {to.get('mode')} ({kc.get('relation')})"
            if kc.get("pivot_symbol"):
                change += f", pivot {kc['pivot_symbol']} = {kc.get('pivot_from_numeral')} → {kc.get('pivot_to_numeral')}"
            entry["key_change"] = change
        entry["chords"] = list(chords)
        cliches = [
            f"{lc.get('direction', '')} {'-'.join(lc.get('notes') or [])} over held "
            f"{'/'.join(lc.get('held_tones') or [])} ({' '.join(lc.get('chord_symbols') or [])})"
            for lc in section.get("line_cliches") or []
        ]
        if cliches:
            entry["line_cliches"] = cliches
        areas = section.get("key_areas") or []
        if areas:
            entry["key_areas"] = " ".join(
                (a.get("key") or {}).get("root_name", "?") for a in areas
            )
        cycle = section.get("key_cycle")
        if cycle:
            entry["key_cycle"] = f"major thirds: {', '.join(cycle.get('keys') or [])}"
        cadences = [c.get("detail", "") for c in section.get("cadences") or []]
        if cadences:
            entry["cadences"] = cadences
        runs = [
            f"{r.get('direction', '')} {'-'.join(r.get('notes') or [])}".strip()
            for r in section.get("chromatic_runs") or []
        ]
        if runs:
            entry["chromatic_bass_runs"] = list(dict.fromkeys(runs))
        # Repeated progressions are visible in the chord list itself.
        other = [
            p.get("detail", "")
            for p in section.get("patterns") or []
            if p.get("type") != "repeated_progression"
        ]
        if other:
            entry["patterns"] = list(dict.fromkeys(other))[:10]
        out["sections"].append(entry)
    return out


def build_user_prompt(analysis_json: dict[str, Any]) -> str:
    """Build the user message from a compact form of the analysis."""
    title = analysis_json.get("title") or "Unknown"
    artist = analysis_json.get("artist") or "Unknown"
    digest = compact_analysis(analysis_json)
    return (
        f"Song: {title} by {artist}\n\n"
        "Analysis (each chord is symbol=roman numeral:function, with notes in brackets; "
        "a section with same_as has the same chords as the section it names):\n"
        f"{json.dumps(digest, ensure_ascii=False, separators=(',', ':'))}"
    )


def _parse_response(text: str) -> dict[str, Any]:
    """Extract structured JSON from LLM output.

    Handles: raw JSON, markdown-fenced JSON, or plain text fallback.
    """
    stripped = text.strip()

    # Try raw JSON first
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass

    # Try extracting from markdown code fence
    if "```" in stripped:
        # Find content between first ``` and last ```
        start = stripped.find("```")
        end = stripped.rfind("```")
        if start != end:
            inner = stripped[start + 3 : end]
            # Remove optional language tag (e.g., ```json)
            if inner.startswith("json"):
                inner = inner[4:]
            inner = inner.strip()
            try:
                return json.loads(inner)
            except json.JSONDecodeError:
                pass

    # Fallback: return plain text as overall summary
    return {
        "sections": [],
        "overall_summary": stripped,
    }


async def _call_claude(api_key: str, user_prompt: str) -> str:
    """Call Claude API and return the text response."""
    from anthropic import AsyncAnthropic

    client = AsyncAnthropic(api_key=api_key)
    message = await client.messages.create(
        model="claude-sonnet-4-5-20250929",
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return message.content[0].text


async def _call_openai(
    api_key: str,
    user_prompt: str,
    *,
    model: str = "gpt-4o",
    base_url: str | None = None,
) -> str:
    """Call OpenAI, or an OpenAI-compatible API at base_url, and return the text."""
    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=90)
    response = await client.chat.completions.create(
        model=model,
        max_tokens=4096,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    )
    return response.choices[0].message.content


async def _generate_free(user_prompt: str) -> str:
    """Try each free provider in turn; raise if none is set up or all fail."""
    providers = get_free_llm_providers()
    if not providers:
        raise LLMNotConfiguredError("No LLM provider configured")
    errors = []
    for p in providers:
        try:
            return await _call_openai(
                p["api_key"], user_prompt, model=p["model"], base_url=p["base_url"]
            )
        except Exception as exc:  # rate limit, outage: fall through to the next one
            errors.append(f"{p['name']}: {exc}")
    raise RuntimeError("LLM API call failed: " + " | ".join(errors))


async def generate_llm_analysis(
    analysis_json: dict[str, Any],
    *,
    user_api_key: str | None = None,
    user_provider: str | None = None,
    use_free: bool = False,
) -> dict[str, Any]:
    """Generate a harmonic narrative.

    Priority: user-supplied key (from request header) > server's paid key
    (unless use_free) > free providers (Groq, then Cloudflare).
    Raises LLMNotConfiguredError if no provider is configured.
    Raises RuntimeError on LLM API errors.
    """
    user_prompt = build_user_prompt(analysis_json)

    if user_api_key and user_provider:
        provider, api_key = user_provider, user_api_key
    else:
        config = None if use_free else get_llm_config()
        if config is None:
            return _parse_response(await _generate_free(user_prompt))
        provider, api_key = config

    try:
        if provider == "claude":
            raw = await _call_claude(api_key, user_prompt)
        else:
            raw = await _call_openai(api_key, user_prompt)
    except Exception as exc:
        raise RuntimeError(f"LLM API call failed: {exc}") from exc

    return _parse_response(raw)
