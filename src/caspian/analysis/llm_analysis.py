"""On-demand LLM harmonic narrative generation."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import time
from pathlib import Path
from typing import Any

from caspian.analysis.writeup_checks import (
    check_intervals,
    display_symbol,
    drop_false_borrowed,
    drop_false_mediant,
    drop_false_pedal,
    fix_false_secondary,
    fix_names,
    interval_fact,
)

# Load .env from project root if present
_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"
if _ENV_FILE.exists():
    for line in _ENV_FILE.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())


logger = logging.getLogger(__name__)


class LLMNotConfiguredError(Exception):
    """Raised when no LLM provider is configured."""


class LLMBusyError(RuntimeError):
    """Every free provider is over its rate limit right now: try again in a minute."""

    def __init__(self, message: str, *, limit: str | None = None, retry_in: float | None = None):
        super().__init__(message)
        self.limit = limit  # TPM / TPD / RPM / RPD, from the provider's message
        self.retry_in = retry_in  # seconds, when the provider said


# Groq's 429 says how long to wait: "Please try again in 292.5ms" / "in 1.5s".
_RETRY_IN = re.compile(r"try again in\s+(?:(\d+)m)?([\d.]+)(ms|s)\b")
_MAX_WAIT = 15.0  # seconds; longer than this, tell the visitor instead of holding the request


# Groq's 429 names the limit hit: "... on tokens per day (TPD): Limit 200000, Used ...".
_LIMIT_NAME = re.compile(r"\((TPM|TPD|RPM|RPD)\)")


def _limit_hit(exc: Exception) -> str | None:
    m = _LIMIT_NAME.search(str(exc))
    return m.group(1) if m else None


def _retry_after(exc: Exception) -> float | None:
    m = _RETRY_IN.search(str(exc))
    if not m:
        return None
    secs = float(m.group(2)) / (1000 if m.group(3) == "ms" else 1) + 60 * int(m.group(1) or 0)
    return secs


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
(e.g. F–Am–Cm/Eb–D7: F, E, Eb, D over a held C). It adds motion and tension to static harmony. \
The held note is inside the chords, not necessarily in the bass; don't call it a bass note.
- "chromatic mediant": chords whose roots are a third apart, same quality, sharing only one \
note (F and Ab, F and Db). It sounds bigger and more dramatic than a diatonic move.
- Borrowed chords are modal interchange: taken from the parallel minor or another mode, \
usually to darken the colour (iv in a major key).
- "key_areas": the section moves through keys, each reached by its own V7 or ii–V (a chord \
written "D7=bIII7>V7/G" is V7 in G there). "key_cycle": three of those keys a major third \
apart, the Coltrane changes of "Giant Steps"; they split the octave in three equal parts.
- "cadences": V–I authentic (strongest), IV–I plagal, iv–I minor plagal, ending on V half cadence.
- A cadence closes a phrase. A "deceptive" note on a chord in the middle of a section means \
V went somewhere other than I there; call it a deceptive move, and call it a deceptive \
cadence only at the end of a section.
- "chromatic mediant of X" names the chord it relates to: always name both chords, \
e.g. "E7 to G". Use the term only where the data marks it.
- "chromatic_bass_runs" are lines in the bass; "pedal" is a held bass note under changing chords.
Use only facts the data gives. Call a chord borrowed only where its entry says \
"Borrowed from"; a chord of the key (iv in a minor key, Gm in D minor) is not borrowed, and \
the mode it comes from is the one the data names. Intervals between keys are given in \
brackets in "key_areas" and "key_change" (e.g. "semitone up"): copy them, and never work \
out an interval between keys yourself.
Explain why each device matters to the listener, in plain words. Never invent a device \
the data doesn't show; the data has chords only, so say nothing specific about melody, \
voicings or instrumentation. Spell chords exactly as the data does. Never mention the data \
itself: no field names, positions or numbers of chords.

Your task is to synthesize this data into a readable musicological narrative. For each section, \
describe the harmonic language, notable progressions, and any emotional or stylistic implications. \
Then provide an overall summary covering the song's harmonic character, genre conventions, \
and songwriter style.

Respond in the same language as the song title and artist name, and write the title and \
artist exactly as given. Call a chord a secondary dominant only where its entry names one \
(e.g. "V7/IV"); the V of the key (A or Asus4 in D minor) is the dominant itself. \
For Israeli songs, respond in Hebrew.

When writing in Hebrew, write the way an Israeli music teacher explains a song to a student: \
short, plain sentences in everyday Hebrew, correct grammar (gender and number agree: \
"הפופ הישראלי", "הקדנצות"). Use only real Hebrew words; never invent a word, never \
translate an English term word by word, and never transliterate one. If you are not sure \
of a word, say the idea in simpler words. Terms (from Hebrew Wikipedia):
- אקורד, בס, סולם (a key is always "סולם", never "מפתח" or "טון"), טוניקה, דומיננטה, \
סובדומיננטה, דומיננטה שניונית, מודולציה, מתח, פתרון, צבע.
- A progression is "מהלך אקורדים" (or "המהלך"); never "קידמה".
- Keys: write the key's letter and the word מינור or מז'ור, exactly like "A מינור" or \
"Bb מז'ור" (the app turns it into the Hebrew name). Never write "מינור טבעי של A".
- Modes: יוני, דורי, פריגי, לידי, מיקסולידי, אאולי (e.g. "אקורד שאול מהמודוס הדורי"). \
Never write a mode's English name.
- "סולם מקביל" means only the relative key (רה מינור and פה מז'ור). For the same tonic \
in major and minor (רה מינור to רה מז'ור), say "אותה טוניקה במז'ור".
- קדנצה אותנטית for V–I, קדנצה פלגאלית for IV–I, חצי קדנצה for a section ending on V, \
קדנצה מטעה for a deceptive cadence at the end of a section, and "מהלך מטעה" for one \
in the middle. Plural: קדנצות.
- Say "פעמיים" (twice), never "שני פעמים"; "הסולם", never "הסולמת"; a progression is \
"המהלך", never "הקידום".
- "נקודת עוגב" means only a held bass note (pedal); never use it for anything else.
- Secondary dominants are "דומיננטות שניוניות"; a chain of falling fifths is "קווינטות \
יורדות" (as in מעגל הקווינטות). Never write made-up words such as "סעקונדרי", "מדנט", \
"פדלי", "כרומטיקה".
- A pivot chord is "אקורד ציר", or in plain words "אקורד המשותף לשני הסולמות"; a borrowed \
chord is "אקורד שאול מהסולם המינורי" (or from the mode the data names); a chromatic mediant \
is "אקורד ששורשו במרחק טרצה ויש לו צליל משותף אחד בלבד עם X"; a line cliché is \
"קו כרומטי בתוך האקורדים מעל צליל קבוע".
- Feelings: מלנכולי, עצוב, מואר, מתוח, רגוע, מרגש. Don't pile up images; one clear \
sentence on how it sounds is better than three vague ones.
Count intervals carefully: E to G is a minor third (טרצה קטנה), G to B a major third \
(טרצה גדולה). Keep chord symbols and roman numerals in Latin letters, and write no other \
English or Latin words: not "line cliché", "chromatic", "mediant", "pivot", "Dorian", \
"inversion" or any other.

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
# Production model on https://console.groq.com/docs/models (checked 13 Dec 2026).
DEFAULT_GROQ_FALLBACK_MODEL = "openai/gpt-oss-20b"
DEFAULT_CLOUDFLARE_MODEL = "@cf/google/gemma-4-26b-a4b-it"


# A provider whose key was refused (401/403: revoked or wrong key) is left out
# for this long, so /api/llm-status says the free write-up is off and the page
# asks for the visitor's own key instead of offering a button that always fails
# (Groq key revoked 2026-12-14).
KEY_REFUSED_SECONDS = 15 * 60
_key_refused_at: dict[str, float] = {}


def _key_id(base_url: str, api_key: str) -> str:
    import hashlib
    return hashlib.sha256(f"{base_url}\n{api_key}".encode()).hexdigest()


def _key_refused(p: dict[str, str]) -> bool:
    import time
    at = _key_refused_at.get(_key_id(p["base_url"], p["api_key"]))
    return at is not None and time.monotonic() - at < KEY_REFUSED_SECONDS


def get_free_llm_providers() -> list[dict[str, str]]:
    """Free providers configured on the server and not refusing their key, in the order to try them."""
    return [p for p in _configured_free_providers() if not _key_refused(p)]


def _configured_free_providers() -> list[dict[str, str]]:
    providers = []
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    if groq_key:
        model = os.environ.get("GROQ_MODEL", "").strip() or DEFAULT_GROQ_MODEL
        providers.append({
            "name": "groq",
            "base_url": "https://api.groq.com/openai/v1",
            "api_key": groq_key,
            "model": model,
        })
        # Used only when the main model is over its limit. Groq lists each
        # model's limits separately (console.groq.com/docs/rate-limits), and on
        # 13 Dec 2026 120b ran out for every visitor. Set to "off" to disable.
        fallback = os.environ.get("GROQ_FALLBACK_MODEL", "").strip() or DEFAULT_GROQ_FALLBACK_MODEL
        if fallback.lower() != "off" and fallback != model:
            providers.append({
                "name": "groq-fallback",
                "base_url": "https://api.groq.com/openai/v1",
                "api_key": groq_key,
                "model": fallback,
                "only_after_busy": "1",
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
    label = f"{display_symbol(chord.get('symbol', '?'))}={chord.get('roman_numeral', '?')}"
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
    if chord.get("deceptive_resolution") and (
        chord.get("secondary_dominant") or not chord.get("is_inverted")
    ):
        # An inverted V (D/F# in G) on its way to vi is a bass line walking down
        # (G-F#-E), not a deceptive cadence: the bass run already says so.
        notes.append(str(chord["deceptive_resolution"]))
    mediant = next(
        (i for i in chord.get("interpretations") or [] if i.get("type") == "chromatic_mediant"),
        None,
    )
    if mediant and not any("hromatic mediant" in n for n in notes):
        # "Chromatic mediant of E7: roots a minor third apart" -> "chromatic mediant of E7"
        detail = str(mediant.get("detail") or "").split(":")[0].strip()
        notes.append(detail[:1].lower() + detail[1:] if detail else "chromatic mediant")
    notes = list(dict.fromkeys(n for n in notes if n))
    return f"{label} ({'; '.join(notes)})" if notes else label


_POSITIONS = re.compile(r"\s*\(positions? [\d\-–, ]+\)")
_SHARP_TO_FLAT = {"C#": "Db", "D#": "Eb", "F#": "Gb", "G#": "Ab", "A#": "Bb"}
_FLAT_TO_SHARP = {v: k for k, v in _SHARP_TO_FLAT.items()}


def _is_hebrew(text: str) -> bool:
    return any("\u0590" <= ch <= "\u05ff" for ch in text)


_NOTE_NAME = re.compile(r"[A-G][#b]?")
_PITCH = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def _spell_run_note(
    note: str, direction: str, scale: set[int] | None = None, written: set[str] | None = None
) -> str:
    """Spell a chromatic note the usual way: sharps going up, flats coming down.

    The engine names black keys with sharps, so a descending run under
    Bb and Ab chords read "A#-A-G#-G". Notes of the key (F# in G) keep
    their name.
    """
    if len(note) == 2 and note[0] in _PITCH and note[1] in "#b":
        pc = (_PITCH[note[0]] + (1 if note[1] == "#" else -1)) % 12
        if scale and pc in scale:
            return note
        other = _SHARP_TO_FLAT.get(note) or _FLAT_TO_SHARP.get(note)
        if written and note not in written and other in written:
            return other  # the sheet's own chord names it that way (C#m, not Dbm)
        if written and note in written:
            return note
    if direction.startswith("desc"):
        return _SHARP_TO_FLAT.get(note, note)
    if direction.startswith("asc"):
        return _FLAT_TO_SHARP.get(note, note)
    return note


# Hebrew names, as Hebrew Wikipedia writes them ("טוקטה ופוגה ברה מינור",
# "סי במול מז'ור", "פה דיאז מינור"); modes from he.wikipedia.org/wiki/מודוס_(מוזיקה).
_SOLFEGE = {"C": "דו", "D": "רה", "E": "מי", "F": "פה", "G": "סול", "A": "לה", "B": "סי"}
_HEBREW_MODE = {
    "major": "מז'ור", "natural_minor": "מינור", "harmonic_minor": "מינור הרמוני",
    "melodic_minor": "מינור מלודי", "dorian": "דורי", "phrygian": "פריגי",
    "phrygian_dominant": "פריגי עם טרצה גדולה (אהבה רבה)", "mixolydian": "מיקסולידי",
}
# How the new key relates to the old one, in the words a Hebrew musician uses.
# "סולם מקביל" is the relative key in Hebrew (the opposite of English "parallel"):
# he.wikipedia.org/wiki/סולם_מקביל
_HEBREW_RELATION = {
    "parallel": "אותה טוניקה, מעבר בין מינור למז'ור",
    "relative": "הסולם המקביל, עם אותם סימני היתק",
    "dominant": "סולם הדומיננטה, קווינטה מעל",
    "subdominant": "סולם הסובדומיננטה, קוורטה מעל",
    "chromatic_mediant": "סולם ששורשו במרחק טרצה, מאותו סוג (מז'ור או מינור)",
    "other": "סולם רחוק",
}


def _latin_key(root: str | None, mode: str | None) -> str:
    """'A minor', 'Bb major', 'D dorian': what the model reads.

    The model is given letters, not Hebrew names: given "לה מינור" it wrote
    "רה מינור" for an A-minor song (live, 13 Dec 2026). The Hebrew name is put
    in afterwards, by tidy_hebrew.
    """
    m = (mode or "").replace("natural_minor", "minor").replace("_", " ")
    return f"{root or '?'} {m}".strip()


def _key_name(root: str | None, mode: str | None, hebrew: bool) -> str:
    """'D natural_minor' for the model in English, 'רה מינור' in Hebrew."""
    if not hebrew or not root or root[0] not in _SOLFEGE:
        return f"{root or '?'} {mode or ''}".strip()
    name = _SOLFEGE[root[0]] + {"#": " דיאז", "b": " במול"}.get(root[1:], "")
    return f"{name} {_HEBREW_MODE.get(mode or '', mode or '')}".strip()


_AUTO_SECTION = re.compile(r"^section_\d+$")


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
    hebrew = _is_hebrew(f"{analysis_json.get('title') or ''}{analysis_json.get('artist') or ''}")
    out: dict[str, Any] = {
        "key": _latin_key(key.get("root_name"), key.get("mode")),
        "sections": [],
    }
    seen: dict[tuple[str, ...], str] = {}
    untitled = 0
    for section in analysis_json.get("sections") or []:
        chords = tuple(_chord_label(c) for c in section.get("chords") or [])
        if not chords:
            continue  # a lyrics-only block: nothing to say about its harmony
        # Sheets leave many blocks unnamed; the narrative still needs a heading.
        # Named the way the page names them (teacher notes, Play view): "חלק 1",
        # "חלק 2"... counted among the unnamed blocks that have chords. The
        # write-up said "קטע 3" where the notes said "חלק 2" (13 Dec 2026).
        name = (section.get("name") or "").strip()
        if not name or _AUTO_SECTION.match(name):
            untitled += 1
            name = f"חלק {untitled}" if hebrew else f"Part {untitled}"
        if chords in seen:
            out["sections"].append({"name": name, "repeats": seen[chords]})
            continue
        seen.setdefault(chords, name)
        entry: dict[str, Any] = {"name": name}
        skey = section.get("key") or {}
        if skey and (skey.get("root_name"), skey.get("mode")) != (key.get("root_name"), key.get("mode")):
            entry["key"] = _latin_key(skey.get("root_name"), skey.get("mode"))
        kc = section.get("key_change")
        if kc:
            to = kc.get("to_key") or {}
            frm = kc.get("from_key") or {}
            frm_name = _latin_key(frm.get("root_name"), frm.get("mode"))
            to_name = _latin_key(to.get("root_name"), to.get("mode"))
            relation = kc.get("relation")
            if hebrew:
                relation = _HEBREW_RELATION.get(relation or "", relation)
            change = f"from {frm_name} to {to_name} ({relation}"
            step = interval_fact(frm.get("root_name"), to.get("root_name"), hebrew)
            change += f", {step})" if step else ")"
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
            # Each step's interval is worked out here: the model gets them wrong
            # (it called Ab, A, Bb, B "a major third apart", live 13 Dec 2026).
            keys = [a.get("key") or {} for a in areas]
            text = _latin_key(keys[0].get("root_name"), keys[0].get("mode"))
            for prev, nxt in zip(keys, keys[1:]):
                step = interval_fact(prev.get("root_name"), nxt.get("root_name"), hebrew)
                text += f" → ({step}) " if step else " → "
                text += _latin_key(nxt.get("root_name"), nxt.get("mode"))
            entry["key_areas"] = text
        cycle = section.get("key_cycle")
        if cycle:
            entry["key_cycle"] = f"major thirds: {', '.join(cycle.get('keys') or [])}"
        cadences = [c.get("detail", "") for c in section.get("cadences") or []]
        if cadences:
            entry["cadences"] = cadences
        scale = set((section.get("key") or key).get("scale_pitches") or [])
        written = set(_NOTE_NAME.findall(" ".join(c.get("symbol", "") for c in section.get("chords") or [])))
        runs = [
            f"{r.get('direction', '')} "
            f"{'-'.join(_spell_run_note(n, r.get('direction', ''), scale, written) for n in r.get('notes') or [])}".strip()
            for r in section.get("chromatic_runs") or []
        ]
        if runs:
            entry["chromatic_bass_runs"] = list(dict.fromkeys(runs))
        # Repeated progressions are visible in the chord list itself.
        other = [
            _POSITIONS.sub("", p.get("detail", "")).strip()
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
    # Live 14 Dec 2026: "Let It Be" by The Beatles came back in Hebrew. The
    # language follows the title and artist, the same test _tidy uses.
    named = f"{analysis_json.get('title') or ''}{analysis_json.get('artist') or ''}"
    language = ""
    if _is_hebrew(named):
        language = "Write the whole answer in Hebrew.\n\n"
    elif re.search(r"[A-Za-z]", named):
        language = "Write the whole answer in English.\n\n"
    return (
        f"Song: {title} by {artist}\n\n{language}"
        "Analysis (each chord is symbol=roman numeral:function, with notes in brackets; "
        "a section with repeats has the same chords as the section it names):\n"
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
    extra: dict[str, Any] = {}
    effort = os.environ.get("GROQ_REASONING_EFFORT", "").strip()
    if effort and model.startswith("openai/gpt-oss"):
        # Fewer reasoning tokens use less of the tokens-a-day budget; low,
        # medium and high are Groq's values for gpt-oss
        # (https://console.groq.com/docs/reasoning). Unset: the model's default,
        # so the wording Ishay approved isn't traded for tokens.
        extra["reasoning_effort"] = effort
    response = await client.chat.completions.create(
        model=model,
        max_tokens=4096,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        **extra,
    )
    usage = getattr(response, "usage", None)
    if usage is not None:
        logger.info(
            "LLM usage model=%s prompt=%s completion=%s total=%s",
            model, getattr(usage, "prompt_tokens", None),
            getattr(usage, "completion_tokens", None), getattr(usage, "total_tokens", None),
        )
    return response.choices[0].message.content


async def _generate_free(user_prompt: str, used: dict[str, Any] | None = None) -> str:
    """Try each free provider in turn; raise if none is set up or all fail.

    used, when given, gets the model that answered under "model".
    """
    providers = get_free_llm_providers()
    if not providers:
        raise LLMNotConfiguredError("No LLM provider configured")
    errors = []
    busy = True
    limit: str | None = None
    retry_in: float | None = None
    last_busy = False
    for p in providers:
        if (p.get("only_after_busy") and not last_busy) or _key_refused(p):
            continue
        for attempt in (1, 2):
            try:
                raw = await _call_openai(
                    p["api_key"], user_prompt, model=p["model"], base_url=p["base_url"]
                )
                if used is not None:
                    used["model"] = p["model"]
                return raw
            except Exception as exc:  # rate limit, outage: fall through to the next one
                status = getattr(exc, "status_code", None)
                rate_limited = status == 429
                if status in (401, 403):
                    import time
                    _key_refused_at[_key_id(p["base_url"], p["api_key"])] = time.monotonic()
                    logger.warning("LLM %s refused the server's key (%s)", p["name"], status)
                wait = _retry_after(exc) if rate_limited else None
                # Live 13 Dec 2026: Groq's 8000 tokens a minute ran out mid-song
                # ("try again in 292.5ms"); one wait and retry gets it through.
                if attempt == 1 and wait is not None and wait <= _MAX_WAIT:
                    await asyncio.sleep(wait + 0.5)
                    continue
                if rate_limited:
                    limit = limit or _limit_hit(exc)
                    if wait is not None:
                        retry_in = wait if retry_in is None else min(retry_in, wait)
                    logger.warning(
                        "LLM %s %s rate limited: %s, retry in %s s",
                        p["name"], p["model"], _limit_hit(exc), wait,
                    )
                last_busy = rate_limited
                busy = busy and rate_limited
                errors.append(f"{p['name']}: {exc}")
                break
    if busy:
        raise LLMBusyError(
            "LLM providers rate limited: " + " | ".join(errors), limit=limit, retry_in=retry_in
        )
    raise RuntimeError("LLM API call failed: " + " | ".join(errors))


class WriteupCache:
    """The model's raw answers, by prompt, on the Fly volume.

    The same song asks the same prompt, and each write-up costs a few
    thousand of the free plan's daily tokens. The raw text is kept, so the
    checks in _tidy still run on every answer, including fixes added later.
    """

    def __init__(self, cache_dir: Path | str, max_age_days: float = 30):
        self.dir = Path(cache_dir)
        self.max_age = max_age_days * 86400

    def _path(self, user_prompt: str) -> Path:
        key = hashlib.sha256(f"{SYSTEM_PROMPT}\0{user_prompt}".encode()).hexdigest()
        return self.dir / f"{key}.json"

    def get(self, user_prompt: str) -> dict[str, Any] | None:
        """{"raw": text, "model": name} for a prompt answered before, or None."""
        path = self._path(user_prompt)
        try:
            if time.time() - path.stat().st_mtime > self.max_age:
                return None
            entry = json.loads(path.read_text(encoding="utf-8"))
            return entry if isinstance(entry.get("raw"), str) else None
        except (OSError, ValueError, AttributeError):
            return None

    def put(self, user_prompt: str, raw: str, model: str | None = None) -> None:
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            self._path(user_prompt).write_text(
                json.dumps({"raw": raw, "model": model}), encoding="utf-8"
            )
        except OSError:
            logger.warning("Could not save write-up to cache", exc_info=True)


writeup_cache = WriteupCache(os.environ.get("CASPIAN_WRITEUP_CACHE", ".data/writeups"))


async def _generate_free_cached(user_prompt: str, used: dict[str, Any]) -> str:
    hit = writeup_cache.get(user_prompt)
    if hit is not None:
        logger.info("LLM write-up served from cache")
        used["model"] = hit.get("model")
        used["cached"] = True
        return hit["raw"]
    raw = await _generate_free(user_prompt, used)
    # Only answers that parse into sections are worth keeping.
    if raw and _parse_response(raw).get("sections"):
        writeup_cache.put(user_prompt, raw, used.get("model"))
    return raw


_MODE_WORDS = {
    "ionian": "היוני", "dorian": "הדורי", "phrygian": "הפריגי", "lydian": "הלידי",
    "mixolydian": "המיקסולידי", "aeolian": "האאולי", "locrian": "הלוקרי",
}
# Words the free model kept writing on 13 Dec 2026 despite the prompt, and
# what a Hebrew musician says instead.
_HEBREW_FIXES = [
    (re.compile(r"(?:ה[\-\u2011\u05be]?)?\b(" + "|".join(_MODE_WORDS) + r")\b", re.IGNORECASE),
     lambda m: "המודוס " + _MODE_WORDS[m.group(1).lower()]),
    (re.compile(r"קדנצאות"), lambda m: "קדנצות"),
    (re.compile(r"(?<![\u05d0-\u05ea])(ה?)קידמה(?![\u05d0-\u05ea])"), lambda m: m.group(1) + "התקדמות"),  # feminine, like קידמה
    (re.compile(r"מלטולי"), lambda m: "מלנכולי"),
    # "IV משאול מהדורי": the word is שאול (borrowed); משאול isn't Hebrew.
    (re.compile(r"(?<![\u05d0-\u05ea])(ה?)משאול(ים|ות|ה)?(?![\u05d0-\u05ea])"),
     lambda m: m.group(1) + "שאול" + (m.group(2) or "")),
    (re.compile(r"קנדצ"), lambda m: "קדנצ"),  # a typo the model makes: קנדצה
    # Seen live on שיר לשלום, 13 Dec 2026 18:20 UTC:
    # "ב‑A מינור": a key named in Latin letters gets its Hebrew name.
    # "מינור טבעי של D" -> "D מינור", named in Hebrew by the next rule.
    (re.compile(r"(מינור|מז'ור)(?:\s+טבעי)?\s+של\s+([A-G][#b]?)(?![A-Za-z0-9])"),
     lambda m: m.group(2) + " " + m.group(1)),
    (re.compile(r"(?<![A-Za-z])([A-G][#b]?)\s+(מינור)\s+טבעי"), lambda m: m.group(1) + " " + m.group(2)),
    # A Hebrew prefix takes the Hebrew name without the hyphen: "בלה מינור".
    (re.compile(r"(?:(?<=[\u05d0-\u05ea])[\-\u2011\u05be])?(?<![A-Za-z])([A-G])([#b]?)\s+(מינור|מז'ור)"),
     lambda m: _key_name(m.group(1) + m.group(2), "major", True).split(" מז'ור")[0] + " " + m.group(3)),
    # "אקורד כרומטי מדנט של C": mediant transliterated.
    (re.compile(r"(?:אקורד\s+)?כרומטי\s+מד(?:י?א)?נט(?:ה)?\s+של\s+(\S+)"),
     lambda m: "אקורד ששורשו במרחק טרצה מ‑" + m.group(1)),
    (re.compile(r"(?:ו?י[\-\u2011]?)?סעקונדרי(?:ים)?"), lambda m: "דומיננטות שניוניות"),
    # "האקורד הכרומטי המדינט", "המדיאנטים הכרומטיים", "מדיאנט כרומטי" (live, 13 Dec).
    (re.compile(r"(ה?)אקורד\s+ה?כרומטי\s+ה?מדי?א?נט"), lambda m: m.group(1) + "אקורד ששורשו במרחק טרצה"),
    (re.compile(r"(ה?)אקורד\s+ה?מדי?א?נט\s+ה?כרומטי"), lambda m: m.group(1) + "אקורד ששורשו במרחק טרצה"),
    (re.compile(r"(ה?)מדי?א?נטים\s+ה?כרומטיים"), lambda m: m.group(1) + "אקורדים ששורשם במרחק טרצה"),
    (re.compile(r"(?<![\u05d0-\u05ea])(ה?)מדי?א?נט\s+ה?כרומטי"), lambda m: m.group(1) + "אקורד ששורשו במרחק טרצה"),
    (re.compile(r"קו הבס הפדלי"), lambda m: "נקודת העוגב"),
    # Live, 13 Dec 18:40 UTC, on יום שישי חזר.
    (re.compile(r"קוונט"), lambda m: "קווינט"),
    (re.compile(r"קאדנצ"), lambda m: "קדנצ"),
    (re.compile(r"קדנציות"), lambda m: "קדנצות"),
    (re.compile(r"(ה?)אקורד(ים)?\s+(?:ה?)כרומטי(?:ים)?\s+(?:ה?)ממדי(?:ים)?"),
     lambda m: m.group(1) + ("אקורדים ששורשם" if m.group(2) else "אקורד ששורשו") + " במרחק טרצה"),
    (re.compile(r"ריצות בתחתית"), lambda m: "קווים כרומטיים בבס"),
    (re.compile(r"ריצה בתחתית"), lambda m: "קו כרומטי בבס"),
    # Live, 13 Dec 19:05 UTC, on הללויה: English and transliterated terms.
    (re.compile(r"(?<![\u05d0-\u05ea])(ה?)(?:פרי?גיאן|פריגיאני)(?![\u05d0-\u05ea])"), lambda m: m.group(1) + "פריגי"),
    (re.compile(r"(?<![\u05d0-\u05ea])([ובלמה]{0,3})דוריא[נן](?:י|ית)?(?![\u05d0-\u05ea])"), lambda m: m.group(1) + "דורי"),
    (re.compile(r"(?<![\u05d0-\u05ea])([ובלמה]{0,3})פירי(?![\u05d0-\u05ea])"), lambda m: m.group(1) + "פריגי"),
    (re.compile(r"קרומטי"), lambda m: "כרומטי"),
    (re.compile(r"קווי (?:ה)?קו (ה?כרומטי)(?:ים)?"), lambda m: "קווים " + m.group(1) + "ים"),
    # A key is סולם; "מפתח" in a write-up is always the English "key" translated.
    (re.compile(r"(?<![\u05d0-\u05ea])([ובלמה]{0,3})מפתח(ות)?(?![\u05d0-\u05ea])"),
     lambda m: m.group(1) + ("סולמות" if m.group(2) else "סולם")),
    (re.compile(r"(?:ב?[\-\u2011])?line\s+clich[eé]s?", re.IGNORECASE), lambda m: "קווים כרומטיים מעל צליל קבוע"),
    (re.compile(r"(?:ה?[\-\u2011])?back[\-\u2011\s]?door\s+dominants?", re.IGNORECASE), lambda m: "דומיננטה מהמעלה השביעית המונמכת (bVII7)"),
    (re.compile(r"(?<![\u05d0-\u05ea])הקדנצית(?![\u05d0-\u05ea])"), lambda m: "הקדנצה"),
    # Live, 13 Dec 19:15 UTC, on אין לי ארץ אחרת.
    (re.compile(r"(?<![\u05d0-\u05ea])([ובלמה]{0,3})דוריו[נן](?![\u05d0-\u05ea])"), lambda m: m.group(1) + "דורי"),
    (re.compile(r"(?<![\u05d0-\u05ea])([ובלמה]{0,3})סולמת(?![\u05d0-\u05ea])"), lambda m: m.group(1) + "סולם"),
    (re.compile(r"(?<![\u05d0-\u05ea])(?:שני|שתי)\s+פעמים(?![\u05d0-\u05ea])"), lambda m: "פעמיים"),
    (re.compile(r"(?<![\u05d0-\u05ea])([ובלמה]{0,3})קידום(?![\u05d0-\u05ea])"), lambda m: m.group(1) + "מהלך"),
    # "מהלך" stays (masculine, so the sentence still agrees); "מטעה" is the
    # usual word (musicindex.co.il: קדנצה מדומה, also called קדנצה מטעה).
    (re.compile(r"(?<![\u05d0-\u05ea])(ה?)מהלך(\s+ה?)מדומה(?![\u05d0-\u05ea])"),
     lambda m: m.group(1) + "מהלך" + m.group(2) + "מטעה"),
    # "fifths" read as "whole" (שלמים): "בחמישה שלמים יורדים".
    # Live, 13 Dec 21:50 UTC (coordinator's check after PR 165).
    # "ההשיר": the article written twice. Only before words that don't start
    # with ה themselves (ההרמוניה, ההמשך are right).
    (re.compile(r"(?<![\u05d0-\u05ea])([ובלמש]?)הה(?=(?:שיר|אקורד|סולם|מהלך|בית|פזמון|חלק|בס|קדנצ|מעבר|מודוס|טוניקה|דומיננט|צליל|קו)[\u05d0-\u05ea]*(?![\u05d0-\u05ea]))"),
     lambda m: m.group(1) + "ה"),
    (re.compile(r"(?<![A-Za-z])mel[ae]n[ck]h?ol(?:ia|y|ic)\b", re.IGNORECASE), lambda m: "מלנכוליה"),
    # "האפול": not a Hebrew word; in a sentence about mood the model means "האפל" (dark).
    (re.compile(r"(?<![\u05d0-\u05ea])([ובלמה]{0,3})אפול(?![\u05d0-\u05ea])"), lambda m: m.group(1) + "אפל"),
    # "מפתר" is not a word: a chord "נפתר" (resolves).
    (re.compile(r"(?<![\u05d0-\u05ea])מפתר(?![\u05d0-\u05ea])"), lambda m: "נפתר"),
    (re.compile(r"(?<![\u05d0-\u05ea])שני\s+(חזרות|קדנצות|שורות|פעמים)(?![\u05d0-\u05ea])"),
     lambda m: "פעמיים" if m.group(1) == "פעמים" else "שתי " + m.group(1)),
    # אקורד is masculine: "מופיע האקורד", not "מופיעה".
    (re.compile(r"(?<![\u05d0-\u05ea])(מופיע|חוזר|נשמע|מגיע|נכנס)ת?ה?\s+(ה?אקורד(?![\u05d0-\u05ea]))"),
     lambda m: m.group(1) + " " + m.group(2)),
    # Live, 13 Dec 22:05 UTC, on אין לי ארץ אחרת.
    (re.compile(r"(?<![\u05d0-\u05ea])([ובלמהש]{0,3})מיפתר(ים|ות|ת)?(?![\u05d0-\u05ea])"),
     lambda m: m.group(1) + "נפתר" + (m.group(2) or "")),
    (re.compile(r"(?<![\u05d0-\u05ea])([ובלמהש]{0,3})מטעמים(?![\u05d0-\u05ea])"), lambda m: m.group(1) + "מטעים"),
    # "ו‑פתיחה": a prefix letter takes a hyphen only before Latin letters or digits (ב‑Am).
    (re.compile(r"(?<![\u05d0-\u05ea])([ובלמהש]{1,3})[\-\u2011\u05be](?=[\u05d0-\u05ea])"), lambda m: m.group(1)),
    # Live, 13 Dec 22:30 UTC, on אין לי ארץ אחרת and יושב על הגדר.
    (re.compile(r"(?<![\u05d0-\u05ea])([ובלמהש]{0,3})מטועי(ם|ות)(?![\u05d0-\u05ea])"), lambda m: m.group(1) + "מטעי" + m.group(2)),
    # "האקורד הטוניקה": a noun before its owner takes no ה (אקורד הטוניקה).
    (re.compile(r"(?<![\u05d0-\u05ea])([ובלמש]{0,2})האקורד\s+(ה(?:טוניקה|דומיננטה|סובדומיננטה))(?![\u05d0-\u05ea])"),
     lambda m: m.group(1) + "אקורד " + m.group(2)),
    (re.compile(r"(?<![\u05d0-\u05ea])(ה?)מדיה\s+(?:ה?)כרומטית(?![\u05d0-\u05ea])"), lambda m: m.group(1) + "אקורד ששורשו במרחק טרצה"),
    (re.compile(r"(?<![\u05d0-\u05ea])מודלי\s+(ה?מודוס)"), lambda m: m.group(1)),
    (re.compile(r"(?<![\u05d0-\u05ea])(ה?)פופ\s+המזרחי(?![\u05d0-\u05ea])"), lambda m: (m.group(1) or "ה") + "פופ המזרחי"),
    # Live, 13 Dec 23:15 UTC, on יושב על הגדר.
    (re.compile(r"קוואינט"), lambda m: "קווינט"),
    (re.compile(r"(?<![\u05d0-\u05ea])(ה?)קווינטים\s+(?:ה)?יורדים(?![\u05d0-\u05ea])"),
     lambda m: m.group(1) + "קווינטות " + m.group(1) + "יורדות"),
    (re.compile(r"(?<![\u05d0-\u05ea])נשאר\s+(ה?)תחושת"), lambda m: "נשארת " + m.group(1) + "תחושת"),
    (re.compile(r"(?<![\u05d0-\u05ea])מתוח[\-\u2011]מלנכולית(?![\u05d0-\u05ea])"), lambda m: "מתוחה ומלנכולית"),
    # Again at the end: "קאדנצאות" only becomes "קדנצאות" above.
    (re.compile(r"קדנצ(?:א|י)ות"), lambda m: "קדנצות"),
    (re.compile(r"(?:ב)?חמישה שלמים (יורדים|עולים)"),
     lambda m: "בקווינטות " + ("יורדות" if m.group(1) == "יורדים" else "עולות")),
    # "מינור רה מינור": the mode said before and after the key's name.
    (re.compile(r"(?<![\u05d0-\u05ea])(?:מינור|מז'ור)\s+((?:דו|רה|מי|פה|סול|לה|סי)(?:\s+(?:דיאז|במול))?\s+(?:מינור|מז'ור))"),
     lambda m: m.group(1)),
]


def tidy_hebrew(text: str) -> str:
    """Fix the free model's known slips in a Hebrew write-up (English mode names, made-up words)."""
    for pattern, repl in _HEBREW_FIXES:
        text = pattern.sub(repl, text)
    # English words still left (chords and numerals aside) are logged, so the
    # next ones can be added here.
    left = [
        w for w in re.findall(r"(?<![A-Za-z0-9#/])[A-Za-z][A-Za-z'\-]*(?![A-Za-z0-9#/])", text)
        if not _CHORDISH.fullmatch(w) and (len(w) > 1 or w.islower())
    ]
    if left:
        # A Hebrew write-up has no English words: they are dropped (with a
        # hyphen or prefix joined to them), and logged so a fix can be added.
        logger.info("English left in Hebrew write-up: %s", ", ".join(sorted(set(left))))
        for w in set(left):
            text = re.sub(r"(?:(?<=[\u05d0-\u05ea])[\-\u2011\u05be])?(?<![A-Za-z])" + re.escape(w) + r"(?![A-Za-z])", "", text)
        text = re.sub(r"\s+([,.;:!?])", r"\1", re.sub(r"[ \t]{2,}", " ", text)).strip()
    return text


# Chord symbols and roman numerals that look like words: "Gmaj7", "sus4", "Bbm7b5".
_CHORDISH = re.compile(
    r"[A-G][#b]?(?:m|maj|min|dim|aug|sus|add|M)?[0-9b#/A-Ga-z]*"
    r"|[b#]?[ivIV]+[0-9a-zø°+]*(?:/[b#]?[ivIV]+[0-9]*)?|sus[0-9]*|add[0-9]*|maj[0-9]*|dim[0-9]*"
)


def _chord_facts(analysis_json: dict[str, Any]) -> dict[str, Any]:
    """What the write-up may say about chords and names, as the model saw them."""
    chords: set[str] = set()
    borrowed: set[str] = set()
    secondary: set[str] = set()
    mediants: set[str] = set()
    pedal = False
    for section in analysis_json.get("sections") or []:
        for c in section.get("chords") or []:
            sym = display_symbol(c.get("symbol") or "")
            if not sym:
                continue
            chords.add(sym)
            if not c.get("is_diatonic", True) and any(
                i.get("type") == "borrowed" for i in c.get("interpretations") or []
            ):
                borrowed.add(sym)
            if c.get("secondary_dominant"):
                secondary.add(sym)
            if any(i.get("type") == "chromatic_mediant" for i in c.get("interpretations") or []):
                mediants.add(sym)
        if any(p.get("type") == "pedal_point" for p in section.get("patterns") or []):
            pedal = True
    names = [n.strip() for n in (analysis_json.get("title"), analysis_json.get("artist")) if n and n.strip()]
    return {"chords": chords, "borrowed": borrowed, "secondary": secondary,
            "mediants": mediants, "pedal": pedal, "names": names}


def _check(text: str, hebrew: bool, facts: dict[str, Any]) -> str:
    text = display_symbol(text)
    text = fix_names(text, facts["names"])
    text = check_intervals(text, hebrew)
    text = drop_false_borrowed(text, facts["borrowed"], facts["chords"])
    text = fix_false_secondary(text, facts["secondary"], facts["chords"])
    text = drop_false_mediant(text, facts["mediants"], facts["chords"])
    text = drop_false_pedal(text, facts["pedal"])
    return tidy_hebrew(text) if hebrew else text


def _tidy(result: dict[str, Any], analysis_json: dict[str, Any]) -> dict[str, Any]:
    """Check the write-up against the analysis's facts, and fix Hebrew slips."""
    hebrew = _is_hebrew(f"{analysis_json.get('title') or ''}{analysis_json.get('artist') or ''}")
    facts = _chord_facts(analysis_json)
    for section in result.get("sections") or []:
        if isinstance(section.get("narrative"), str):
            section["narrative"] = _check(section["narrative"], hebrew, facts)
    if isinstance(result.get("overall_summary"), str):
        result["overall_summary"] = _check(result["overall_summary"], hebrew, facts)
    return result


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
            used: dict[str, Any] = {}
            result = _tidy(
                _parse_response(await _generate_free_cached(user_prompt, used)), analysis_json
            )
            result["model"] = used.get("model")
            result["cached"] = bool(used.get("cached"))
            return result
        provider, api_key = config

    try:
        if provider == "claude":
            raw = await _call_claude(api_key, user_prompt)
        else:
            raw = await _call_openai(api_key, user_prompt)
    except Exception as exc:
        raise RuntimeError(f"LLM API call failed: {exc}") from exc

    return _tidy(_parse_response(raw), analysis_json)
