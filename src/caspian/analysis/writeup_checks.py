"""Facts the write-up model is given, and checks on what it wrote.

The free model (gpt-oss-120b) gets intervals wrong when it works them out
itself: live on 13 Dec 2026 it called Ab, A, Bb and B "a major third apart"
(they are a semitone apart). So the digest carries each interval ready-made,
and the narrative is checked against plain pitch arithmetic afterwards: a
sentence that names notes and one interval between them has that interval
corrected when the notes say otherwise. It also called Gm in D minor "borrowed
from Dorian", a chord of the key; a sentence calling a chord borrowed that the
analysis does not mark as borrowed is dropped.
"""

from __future__ import annotations

import logging
import re

logger = logging.getLogger(__name__)

_BASE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}

# Interval names by size in semitones. Hebrew terms as Hebrew music teaching
# writes them: חצי טון, טון, טרצה קטנה/גדולה, קוורטה, טריטון, קווינטה.
_EN = {
    1: "semitone", 2: "whole tone", 3: "minor third", 4: "major third", 5: "perfect fourth",
    6: "tritone", 7: "perfect fifth", 8: "minor sixth", 9: "major sixth",
    10: "minor seventh", 11: "major seventh",
}
_HE = {
    1: "חצי טון", 2: "טון שלם", 3: "טרצה קטנה", 4: "טרצה גדולה", 5: "קוורטה",
    6: "טריטון", 7: "קווינטה", 8: "סקסטה קטנה", 9: "סקסטה גדולה",
    10: "ספטימה קטנה", 11: "ספטימה גדולה",
}


def pitch_class(root: str | None) -> int | None:
    """'Bb' -> 10, 'F#' -> 6; None for anything that isn't a note name."""
    if not root or root[0] not in _BASE:
        return None
    pc = _BASE[root[0]]
    for acc in root[1:]:
        if acc == "#":
            pc += 1
        elif acc == "b":
            pc -= 1
        else:
            return None
    return pc % 12


def interval_fact(frm: str | None, to: str | None, hebrew: bool) -> str | None:
    """'semitone up' from Ab to A; 'perfect fourth down' from G to D (the shorter way)."""
    a, b = pitch_class(frm), pitch_class(to)
    if a is None or b is None or a == b:
        return None
    d = (b - a) % 12
    up = d <= 6
    size = d if up else 12 - d
    if hebrew:
        return f"{_HE[size]} {'למעלה' if up else 'למטה'}"
    return f"{_EN[size]} {'up' if up else 'down'}"


# What a written interval may mean, as sizes in semitones (a fourth up is a
# fifth down, so both count). A bare "טרצה" or "third" may be either third.
_CLAIMS_EN = [
    (r"half[\s-]?steps?|semitones?", {1}),
    (r"whole[\s-]?(?:steps?|tones?)", {2}),
    (r"minor\s+thirds?", {3}),
    (r"major\s+thirds?", {4}),
    (r"perfect\s+fourths?", {5}),
    (r"tritones?", {6}),
    (r"perfect\s+fifths?", {7}),
    (r"minor\s+sixths?", {8}),
    (r"major\s+sixths?", {9}),
]
_CLAIMS_HE = [
    (r"חצי\s+טון", {1}),
    (r"טון\s+שלם|טון\s+אחד", {2}),
    (r"טרצה\s+קטנה|טרצות\s+קטנות", {3}),
    (r"טרצה\s+גדולה|טרצות\s+גדולות", {4}),
    (r"במרחק\s+(?:של\s+)?טרצה(?!\s+(?:קטנה|גדולה))", {3, 4}),
    (r"קוורטה", {5}),
    (r"טריטון", {6}),
    (r"קווינטה(?![א-ת])", {7}),
    (r"סקסטה\s+קטנה", {8}),
    (r"סקסטה\s+גדולה", {9}),
]
_CLAIM_EN = re.compile(r"\b(?:" + "|".join(p for p, _ in _CLAIMS_EN) + r")\b", re.IGNORECASE)
_CLAIM_HE = re.compile("(?:" + "|".join(p for p, _ in _CLAIMS_HE) + ")")

# A note or chord root in Latin letters: "Ab", "F#m7", "A" in "A minor" but
# not the English article "A" ("A semitone up").
_NOTE = re.compile(
    r"(?<![A-Za-z0-9])([A-G](?:#|b(?![a-z]{2}))?)"
    r"(?=(?:m|maj|min|dim|aug|sus|add|M|[0-9]|/|°|ø|\+)|[^A-Za-z]|$|\s+(?:minor|major))"
)
_ARTICLE = re.compile(r"(?<![A-Za-z])A\s+(?!minor|major)[a-z]")
_SENTENCE = re.compile(r"[^.!?\n]+[.!?]?")


def _sizes(match: str, hebrew: bool) -> set[int]:
    for pattern, sizes in _CLAIMS_HE if hebrew else _CLAIMS_EN:
        if re.fullmatch(pattern, match, re.IGNORECASE):
            return sizes
    return set()


def _notes_in(sentence: str) -> list[int]:
    out: list[int] = []
    for m in _NOTE.finditer(sentence):
        if m.group(1) == "A" and _ARTICLE.match(sentence, m.start()):
            continue
        pc = pitch_class(m.group(1))
        if pc is not None and (not out or out[-1] != pc):
            out.append(pc)
    return out


def check_intervals(text: str, hebrew: bool) -> str:
    """Correct an interval the notes in the same sentence contradict.

    Only a sentence with one interval word and notes that are all that same
    distance apart (Ab, A, Bb, B: a semitone each) is changed; anything less
    clear is left as written.
    """
    claim = _CLAIM_HE if hebrew else _CLAIM_EN
    names = _HE if hebrew else _EN

    def fix(sentence: str) -> str:
        found = list(claim.finditer(sentence))
        if len(found) != 1:
            return sentence
        notes = _notes_in(sentence)
        if len(notes) < 2:
            return sentence
        steps = {min((b - a) % 12, (a - b) % 12) for a, b in zip(notes, notes[1:])}
        if len(steps) != 1:
            return sentence
        step = steps.pop()
        said = _sizes(found[0].group(0), hebrew)
        if not said or step in {min(s, 12 - s) for s in said}:
            return sentence
        right = names[step]
        if hebrew and found[0].group(0).startswith("במרחק"):
            right = "במרחק " + right
        logger.info("Write-up interval corrected: %r -> %r in %r", found[0].group(0), right, sentence.strip())
        return sentence[: found[0].start()] + right + sentence[found[0].end():]

    return _SENTENCE.sub(lambda m: fix(m.group(0)), text)


_BORROWED_WORD = re.compile(
    r"(?<![א-ת])(?:[ובלמהש]{0,3})(?:שאול|שאולים|שאולה|נשאל|נשאלו|נשאלת|שאילה)(?![א-ת])"
    r"|\bborrow(?:ed|s|ing)?\b|modal\s+interchange|מודאלי",
    re.IGNORECASE,
)
_NEGATION = re.compile(
    r"\b(?:not|no|isn't|aren't|never)\b|(?<![\u05d0-\u05ea])(?:לא|אין|אינו|אינה|איננו|ללא)(?![\u05d0-\u05ea])",
    re.IGNORECASE,
)
_CHORD = re.compile(r"(?<![A-Za-z0-9])([A-G][#b]?[A-Za-z0-9#b+°ø()]*(?:/[A-G][#b]?)?)")


def drop_false_borrowed(text: str, borrowed: set[str], chords: set[str]) -> str:
    """Drop a sentence that calls a chord borrowed when the analysis doesn't.

    A chord of the key (Gm in D minor) is not borrowed; only sentences whose
    chords are all known to the analysis and none of them marked borrowed are
    dropped, so a sentence naming a really borrowed chord stays.
    """

    def keep(sentence: str) -> str:
        if not _BORROWED_WORD.search(sentence) or _NEGATION.search(sentence):
            return sentence  # "Gm is not borrowed" says the right thing
        named = {c for c in _CHORD.findall(sentence) if c in chords}
        if not named or named & borrowed:
            return sentence
        logger.info("Write-up sentence dropped (chord not borrowed): %r", sentence.strip())
        return ""

    out = _SENTENCE.sub(lambda m: keep(m.group(0)), text)
    return re.sub(r"[ \t]{2,}", " ", out).strip()


_SUS4 = re.compile(r"(?<![A-Za-z0-9#])([A-G][#b]?)4(?=$|/|[^A-Za-z0-9])")


def display_symbol(symbol: str) -> str:
    """'A4' -> 'Asus4', as sheets write a suspended fourth (same as teacherNotes.ts)."""
    return _SUS4.sub(r"\1sus4", symbol)


_SECONDARY_HE = re.compile(
    r"(?<![א-ת])([ובלמהשכ]{0,3})דומיננט(ה|ות)\s+(?:ה?)שניוני(?:ת|ות)(?![א-ת])"
)
_SECONDARY_EN = re.compile(r"\b(an?\s+)?secondary\s+(dominants?)\b", re.IGNORECASE)


def fix_false_secondary(text: str, secondary: set[str], chords: set[str]) -> str:
    """Call a chord a plain dominant when the analysis doesn't mark it secondary.

    Live 13 Dec 2026: Asus4 in D minor (plain V) was called "הדומיננטה שניונית".
    Only sentences whose known chords include no secondary dominant change.
    """

    def fix(sentence: str) -> str:
        if not (_SECONDARY_HE.search(sentence) or _SECONDARY_EN.search(sentence)):
            return sentence
        named = {c for c in _CHORD.findall(sentence) if c in chords}
        if not named or named & secondary:
            return sentence
        logger.info("Write-up: not a secondary dominant: %r", sentence.strip())
        sentence = _SECONDARY_HE.sub(lambda m: m.group(1) + "דומיננט" + m.group(2), sentence)
        return _SECONDARY_EN.sub(
            lambda m: (("a " if m.group(1) else "") + m.group(2)) if m.group(1) else m.group(2), sentence
        )

    return _SENTENCE.sub(lambda m: fix(m.group(0)), text)


def fix_names(text: str, names: list[str]) -> str:
    """Write the song's title and artist exactly as the sheet gives them.

    Live 13 Dec 2026: the sheet's "גלי עטרי" came back as "גלית עטרי". A run
    of words that is nearly a name (each word at most one letter off) becomes
    the name.
    """
    for name in names:
        words = name.split()
        if len(words) < 2 or not all(len(w) >= 2 for w in words):
            continue
        # Each word: itself, or one letter added, dropped or changed.
        def near(w: str) -> str:
            options = {re.escape(w)}
            for i in range(1, len(w) + 1):  # not before the word: that is a prefix (וגלי)
                options.add(re.escape(w[:i]) + r"[א-תA-Za-z]" + re.escape(w[i:]))
            for i in range(len(w)):
                options.add(re.escape(w[:i] + w[i + 1:]))
                options.add(re.escape(w[:i]) + r"[א-תA-Za-z]" + re.escape(w[i + 1:]))
            return "(?:" + "|".join(sorted(options, key=len, reverse=True)) + ")"

        pattern = re.compile(
            r"(?<![\u05d0-\u05eaA-Za-z])([ובלמהש]{0,2}[\-\u2011\u05be]?)("
            + r"\s+".join(near(w) for w in words) + r")(?![\u05d0-\u05eaA-Za-z])"
        )

        def repl(m: re.Match) -> str:
            if m.group(2) != name:
                logger.info("Write-up: name %r written as %r", name, m.group(2))
            return m.group(1) + name

        text = pattern.sub(repl, text)
    return text


_MEDIANT_CLAIM = re.compile(
    r"מדי?א?נט|מדיה\s+כרומטית|ששורש[וםה]\s+במרחק\s+טרצה|\bchromatic\s+mediants?\b",
    re.IGNORECASE,
)
_PEDAL_CLAIM = re.compile(r"נקוד(?:ת|ות)\s+(?:ה)?עוגב|\bpedal(?:\s+(?:point|note|tone))?s?\b", re.IGNORECASE)


def drop_false_mediant(text: str, mediants: set[str], chords: set[str]) -> str:
    """Drop a sentence calling chords chromatic mediants that the analysis doesn't mark.

    Live 13 Dec 2026, יושב על הגדר: Ab, the VII of Bb minor, was called a
    chromatic mediant of F.
    """

    def keep(sentence: str) -> str:
        if not _MEDIANT_CLAIM.search(sentence) or _NEGATION.search(sentence):
            return sentence
        named = {c for c in _CHORD.findall(sentence) if c in chords}
        if not named or named & mediants:
            return sentence
        logger.info("Write-up sentence dropped (no chromatic mediant): %r", sentence.strip())
        return ""

    out = _SENTENCE.sub(lambda m: keep(m.group(0)), text)
    return re.sub(r"[ \t]{2,}", " ", out).strip()


def drop_false_pedal(text: str, has_pedal: bool) -> str:
    """Drop sentences about a pedal point when the analysis found none.

    Live 13 Dec 2026, יושב על הגדר: "נקודת עוגב על A#" under an intro of three Bbm chords.
    """
    if has_pedal:
        return text

    def keep(sentence: str) -> str:
        if not _PEDAL_CLAIM.search(sentence) or _NEGATION.search(sentence):
            return sentence
        logger.info("Write-up sentence dropped (no pedal point): %r", sentence.strip())
        return ""

    out = _SENTENCE.sub(lambda m: keep(m.group(0)), text)
    return re.sub(r"[ \t]{2,}", " ", out).strip()
