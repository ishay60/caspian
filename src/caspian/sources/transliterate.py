"""Hebrew song names typed in Latin letters ("ein li eretz acheret").

Tab4u and Ultimate Guitar list Israeli songs under their Hebrew titles, so a
query in Latin letters finds unrelated songs that happen to share a few
letters ("eretz" -> Matan Peretz). This turns the query into a Hebrew
spelling to search with, and compares titles by their consonants, because
the vowels Hebrew writes (י, ו, א, ה) can't be told from Latin letters.
"""

from __future__ import annotations

import logging
import re

logger = logging.getLogger(__name__)

HEBREW = re.compile(r"[֐-׿]")

_FINAL = {"כ": "ך", "מ": "ם", "נ": "ן", "פ": "ף", "צ": "ץ"}
_DIGRAPHS = {"tz": "צ", "ts": "צ", "sh": "ש", "ch": "ח", "kh": "ח", "ph": "פ", "th": "ת", "zh": "ז"}
_CONSONANTS = {
    "b": "ב", "v": "ב", "g": "ג", "d": "ד", "h": "ה", "z": "ז", "t": "ת", "y": "י",
    "k": "כ", "l": "ל", "m": "מ", "n": "נ", "s": "ס", "p": "פ", "f": "פ", "r": "ר",
    "c": "ק", "q": "ק", "w": "ו", "j": "ג'", "x": "קס",
}
_VOWELS = set("aeiou")
# Short words whose usual spelling the rules would miss.
_WORDS = {"ve": "ו", "u": "ו", "ha": "ה", "et": "את", "el": "אל", "al": "על", "im": "עם", "ze": "זה", "shel": "של"}


def is_latin_query(text: str) -> bool:
    """Letters, all of them Latin: a query that may be a Hebrew name typed in English."""
    return bool(re.search(r"[A-Za-z]", text)) and not HEBREW.search(text)


def _word_to_hebrew(word: str) -> str:
    word = re.sub(r"(.)\1", r"\1", word.lower())  # "acherret" -> "acheret"
    if word in _WORDS:
        return _WORDS[word]
    out: list[str] = []
    i = 0
    while i < len(word):
        two, ch = word[i:i + 2], word[i]
        if i == 0 and ch in _VOWELS:
            # A word starting with a vowel is written with א: ein -> אין, ani -> אני.
            out.append("א")
            if two in ("ei", "ey", "ai", "ay") or ch == "i":
                out.append("י")
                i += 2 if two in ("ei", "ey", "ai", "ay") else 1
            elif ch in "ou":
                out.append("ו")
                i += 1
            else:
                i += 1
            continue
        if two in _DIGRAPHS:
            out.append(_DIGRAPHS[two])
            i += 2
            continue
        if ch in _VOWELS:
            last = i == len(word) - 1 or word[i + 1:] == "h"
            if two in ("ei", "ey", "ai", "ay"):
                out.append("י")
                i += 2
                continue
            if ch == "i":
                out.append("י")
            elif ch in "ou":
                out.append("ו")
            elif last:
                out.append("ה")  # ahava -> אהבה, yafe -> יפה
                i = len(word)
                continue
            i += 1
            continue
        if ch == "h" and i == len(word) - 1:
            i += 1  # a silent final h: ahavah
            continue
        if ch in _CONSONANTS:
            out.append("ו" if ch == "v" and i == 0 else _CONSONANTS[ch])
        i += 1
    if out and out[-1] in _FINAL:
        out[-1] = _FINAL[out[-1]]
    return "".join(out)


def to_hebrew(text: str) -> str:
    """A likely Hebrew spelling of a name typed in Latin letters."""
    words = [w for w in (_word_to_hebrew(w) for w in re.findall(r"[A-Za-z']+", text.replace("'", ""))) if w]
    out: list[str] = []
    for w in words:
        # "ani ve ata": "and" is written on the next word, אני ואתה.
        if out and out[-1] == "ו":
            out[-1] = "ו" + w
        else:
            out.append(w)
    return " ".join(out)


_SKELETON = str.maketrans({
    "ך": "כ", "ם": "מ", "ן": "נ", "ף": "פ", "ץ": "צ",
    "ט": "ת", "ק": "כ", "ח": "כ", "ה": "כ", "ס": "ש", "ו": "ב",
})


def skeleton(word: str) -> str:
    """A Hebrew word's consonants, with letters that sound alike made one.

    Vowel letters (א, ה, ו, י, ע) are dropped only inside the word, where
    spellings differ most (ירושלים / ירושליים); ו counts as ב for "v".
    """
    word = re.sub(r"[^א-ת]", "", word)
    if not word:
        return ""
    head, rest = word[0], re.sub(r"[אהיע]", "", word[1:])
    rest = re.sub(r"ו(?!$)", "", rest)  # ו inside a word is mostly a vowel
    head = "" if head in "אע" else head
    return (head + rest).translate(_SKELETON)


def _same(a: str, b: str) -> bool:
    # A final ו is a vowel (לו / לא) or a v (עכשיו): compare with and without it.
    return a == b or a.rstrip("ב") == b.rstrip("ב") != ""


def sounds_like(query: str, title: str, artist: str = "") -> int:
    """How well a Latin-letter query names a Hebrew song.

    2: the title, word for word; 1: every query word is in the title or
    artist; 0: no match. Like the plain-text match in rank_results.
    """
    q = [w for w in (skeleton(w) for w in to_hebrew(query).split()) if w]
    t = [w for w in (skeleton(w) for w in title.split()) if w]
    if not q:
        return 0
    if len(q) == len(t) and all(_same(a, b) for a, b in zip(q, t)):
        return 2
    pool = t + [w for w in (skeleton(w) for w in artist.split()) if w]
    return 1 if all(any(_same(a, b) for b in pool) for a in q) else 0


# A Hebrew name written in English letters often can't be spelled back by rule:
# "ahava rishona" is אהבה ראשונה, not אהבה רישונה, and Tab4u only finds the
# exact spelling. A language model knows the song names, so it is asked first.
# Both free Groq models are asked: on live (13 Dec 2026) gpt-oss-20b spelled
# ahava rishona, oseh shalom and tipat mazal right but got rak bishvilo
# (רק בשוילו) and hakol over habibi (הכל אוויר חבבי) wrong. Groq counts each
# model's free quota separately (console.groq.com/docs/rate-limits, 13 Dec
# 2026: 30 requests a minute, 1K a day, 8K tokens a minute per model); a
# spelling costs a few hundred tokens of the write-up model's.
SPELL_MODELS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b")
_SPELL_PROMPT = (
    "The user typed the name of a song or singer, in Hebrew written with English "
    "letters. Write it in Hebrew letters, spelled the way the song's title is "
    "spelled. Answer with the Hebrew only. If it is not Hebrew, answer NONE."
)
_spelled: dict[str, str | None] = {}


async def model_spellings(text: str) -> list[str]:
    """The Hebrew spellings the free models give (none without a key)."""
    import asyncio

    answers = await asyncio.gather(*(model_spelling(text, m) for m in SPELL_MODELS))
    return [a for a in dict.fromkeys(answers) if a]


async def model_spelling(text: str, model: str = SPELL_MODELS[0]) -> str | None:
    """The Hebrew spelling a language model gives, or None (no key, error, not Hebrew)."""
    key = model + "\n" + " ".join(text.split()).casefold()
    if key in _spelled:
        return _spelled[key]
    from ..analysis.llm_analysis import get_free_llm_providers

    groq = next((p for p in get_free_llm_providers() if p["name"] == "groq"), None)
    if groq is None:
        return None
    try:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=groq["api_key"], base_url=groq["base_url"], timeout=8, max_retries=0)
        response = await client.chat.completions.create(
            model=model,
            max_tokens=1000,  # reasoning tokens count too
            reasoning_effort="low",
            messages=[{"role": "system", "content": _SPELL_PROMPT}, {"role": "user", "content": text}],
        )
        answer = (response.choices[0].message.content or "").strip()
        if not answer:
            logger.warning("Hebrew spelling from %s came back empty (finish: %s)",
                           model, response.choices[0].finish_reason)
    except Exception as exc:
        logger.warning("Hebrew spelling from %s failed: %s", model, exc)
        return None  # not kept: the next search tries again
    # Keep only a short Hebrew answer: the model may say NONE or explain itself.
    spelled = answer if HEBREW.search(answer) and len(answer) <= 3 * len(text) + 10 else None
    if spelled:
        # Hebrew letters only: no vowel points (Tab4u titles have none), no quotes.
        spelled = " ".join(re.sub(r"[^\u05d0-\u05ea]", "", w) for w in spelled.split()).strip() or None
    if len(_spelled) > 2000:
        _spelled.clear()
    _spelled[key] = spelled
    return spelled
