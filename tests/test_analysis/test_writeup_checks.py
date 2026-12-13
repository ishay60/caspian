"""Facts handed to the write-up model, and checks on its answer."""

from caspian.analysis.llm_analysis import _tidy, compact_analysis
from caspian.analysis.writeup_checks import (
    check_intervals,
    display_symbol,
    drop_false_borrowed,
    interval_fact,
)


def test_interval_fact():
    assert interval_fact("Ab", "A", False) == "semitone up"
    assert interval_fact("G", "D", False) == "perfect fourth down"
    assert interval_fact("B", "Eb", True) == "טרצה גדולה למעלה"
    assert interval_fact("C", "C", False) is None


def test_wrong_interval_corrected():
    # Live 13 Dec 2026: four keys a semitone apart called "a major third apart".
    text = "The keys Ab, A, Bb and B are a major third apart. C to G is a perfect fifth."
    assert check_intervals(text, False) == (
        "The keys Ab, A, Bb and B are a semitone apart. C to G is a perfect fifth."
    )
    assert check_intervals("המעבר מ‑Ab ל‑A במרחק טרצה גדולה.", True) == "המעבר מ‑Ab ל‑A במרחק חצי טון."


def test_right_or_unclear_intervals_left_alone():
    for text in (
        "A semitone up from C to C#.",           # the article "A" is not a note
        "G down to D, a perfect fifth.",         # a fifth down is a fourth up
        "In the third verse C moves to D.",      # "third" alone is not an interval
        "C, E and G: a major third and more.",   # notes not all one distance apart
        "F ו‑A במרחק טרצה.",                     # bare טרצה: either third
    ):
        hebrew = "טרצה" in text
        assert check_intervals(text, hebrew) == text


def test_false_borrowed_sentence_dropped():
    text = "Gm הוא iv שנשאל מהמודוס הדורי. Bb שאול מהמינור. D הוא טוניקה."
    assert drop_false_borrowed(text, {"Bb"}, {"Gm", "Bb", "D"}) == "Bb שאול מהמינור. D הוא טוניקה."
    kept = "Gm is not borrowed; it belongs to D minor."
    assert drop_false_borrowed(kept, set(), {"Gm"}) == kept


def test_sus4_names():
    assert display_symbol("A4") == "Asus4"
    assert display_symbol("A4/C#") == "Asus4/C#"
    assert display_symbol("A7") == "A7"
    assert display_symbol("Asus4") == "Asus4"


def _analysis():
    def chord(sym, roman, borrowed=False):
        c = {"symbol": sym, "roman_numeral": roman, "is_diatonic": not borrowed}
        if borrowed:
            c["interpretations"] = [{"type": "borrowed", "detail": "Borrowed from D minor"}]
        return c

    return {
        "title": "אין לי ארץ אחרת",
        "artist": "גלי עטרי",
        "key": {"root_name": "D", "mode": "natural_minor"},
        "sections": [{
            "name": "בית",
            "chords": [chord("Dm", "i"), chord("Gm", "iv"), chord("A4", "V"), chord("Bb", "bVI", True)],
            "key_areas": [
                {"key": {"root_name": "Ab", "mode": "major"}},
                {"key": {"root_name": "A", "mode": "major"}},
                {"key": {"root_name": "Bb", "mode": "major"}},
            ],
        }],
    }


def test_digest_has_intervals_and_sus4():
    digest = compact_analysis(_analysis())
    section = digest["sections"][0]
    assert section["key_areas"] == (
        "Ab major → (חצי טון למעלה) A major → (חצי טון למעלה) Bb major"
    )
    assert any(c.startswith("Asus4=") for c in section["chords"])


def test_tidy_checks_the_whole_write_up():
    result = {
        "sections": [{"name": "בית", "narrative": "Gm שהוא iv נשאל מהמודוס הדורי. A4 מוביל הביתה."}],
        "overall_summary": "המהלך המדומה חוזר שני פעמים.",
    }
    out = _tidy(result, _analysis())
    assert out["sections"][0]["narrative"] == "Asus4 מוביל הביתה."
    assert out["overall_summary"] == "המהלך המטעה חוזר פעמיים."


def test_words_seen_live_after_pr_165():
    from caspian.analysis.llm_analysis import tidy_hebrew

    assert tidy_hebrew("ההשיר נשמע melankolia.") == "השיר נשמע מלנכוליה."
    assert tidy_hebrew("ההרמוניה וההמשך.") == "ההרמוניה וההמשך."  # real words with הה
    assert tidy_hebrew("האקורד מפתר ל‑Dm.") == "האקורד נפתר ל‑Dm."
    assert tidy_hebrew("שני חזרות של הפזמון.") == "שתי חזרות של הפזמון."
    assert tidy_hebrew("מופיעה האקורד Gm.") == "מופיע האקורד Gm."
    assert tidy_hebrew("הסולם הוא מינור D מינור.") == "הסולם הוא רה מינור."
    assert tidy_hebrew("הצבע האפול.") == "הצבע האפל."


def test_no_latin_words_left_in_hebrew():
    from caspian.analysis.llm_analysis import tidy_hebrew

    out = tidy_hebrew("זה נשמע כמו a groovy line ב‑Gmaj7, ii–V7/IV–bVII7 ו‑Asus4/C#.")
    assert out == "זה נשמע כמו ב‑Gmaj7, ii–V7/IV–bVII7 ו‑Asus4/C#."


def test_names_written_as_the_sheet_gives_them():
    from caspian.analysis.writeup_checks import fix_names

    names = ["אין לי ארץ אחרת", "גלי עטרי"]
    # Live 13 Dec 2026: "גלית עטרי" for the sheet's גלי עטרי.
    assert fix_names("השיר של גלית עטרי וגלי עטרי.", names) == "השיר של גלי עטרי וגלי עטרי."
    assert fix_names("השיר מתחיל ברגע.", names) == "השיר מתחיל ברגע."


def test_plain_dominant_not_called_secondary():
    from caspian.analysis.writeup_checks import fix_false_secondary

    text = "Asus4 משמש כהדומיננטה שניונית. E7 הוא דומיננטה שניונית."
    assert fix_false_secondary(text, {"E7"}, {"Asus4", "E7"}) == (
        "Asus4 משמש כהדומיננטה. E7 הוא דומיננטה שניונית."
    )
    assert fix_false_secondary("A is a secondary dominant.", set(), {"A"}) == "A is a dominant."


def test_word_forms_seen_live_on_ein_li_eretz():
    from caspian.analysis.llm_analysis import tidy_hebrew

    assert tidy_hebrew("אקורדים שמיפתרים, המהלכים המטעמים.") == "אקורדים שנפתרים, המהלכים המטעים."
    assert tidy_hebrew("ו‑פתיחה ו‑מלנכוליה ו‑מתח, ב‑Am.") == "ופתיחה ומלנכוליה ומתח, ב‑Am."


def test_claims_the_analysis_does_not_make_are_dropped():
    from caspian.analysis.writeup_checks import drop_false_mediant, drop_false_pedal

    # Live 13 Dec 2026, יושב על הגדר: Ab (VII in Bb minor) called a chromatic mediant.
    text = "Ab שהיא אקורד מדיה כרומטית של F. Db הוא אקורד ששורשו במרחק טרצה מ‑F."
    assert drop_false_mediant(text, {"Db"}, {"Ab", "F", "Db"}) == "Db הוא אקורד ששורשו במרחק טרצה מ‑F."
    # ...and a pedal point under three Bbm chords, which the analysis didn't find.
    assert drop_false_pedal("הפתיחה נשענת על נקודת עוגב על A#. אחר כך Bbm חוזר.", False) == "אחר כך Bbm חוזר."
    assert drop_false_pedal("נקודת עוגב על A.", True) == "נקודת עוגב על A."


def test_word_forms_seen_live_at_22_30():
    from caspian.analysis.llm_analysis import tidy_hebrew

    assert tidy_hebrew("המהלכים המטועים, שהם האקורד הטוניקה.") == "המהלכים המטעים, שהם אקורד הטוניקה."
    assert tidy_hebrew("מדיה כרומטית") == "אקורד ששורשו במרחק טרצה"


def test_rate_limit_waits_once_then_says_busy(monkeypatch):
    import asyncio

    import pytest

    from caspian.analysis import llm_analysis as L

    class Limited(Exception):
        status_code = 429

    calls, slept = [], []

    async def call(*a, **k):
        calls.append(1)
        if len(calls) == 1:
            raise Limited("Rate limit reached ... Please try again in 292.5ms.")
        return '{"sections": [], "overall_summary": "ok"}'

    async def sleep(s):
        slept.append(s)

    monkeypatch.setattr(L, "get_free_llm_providers", lambda: [{"name": "groq", "api_key": "k", "model": "m", "base_url": "u"}])
    monkeypatch.setattr(L, "_call_openai", call)
    monkeypatch.setattr(L.asyncio, "sleep", sleep)
    assert asyncio.run(L._generate_free("p")) == '{"sections": [], "overall_summary": "ok"}'
    assert len(calls) == 2 and 0.29 < slept[0] < 1.0

    async def always(*a, **k):
        raise Limited("Rate limit reached ... Please try again in 40s.")

    monkeypatch.setattr(L, "_call_openai", always)
    with pytest.raises(L.LLMBusyError):
        asyncio.run(L._generate_free("p"))


def test_word_forms_seen_live_at_23_15():
    from caspian.analysis.llm_analysis import tidy_hebrew

    assert tidy_hebrew("הקוואינטים היורדים") == "הקווינטות היורדות"
    assert tidy_hebrew("נשאר תחושת מתח, תחושת מתוח-מלנכולית.") == "נשארת תחושת מתח, תחושת מתוחה ומלנכולית."
