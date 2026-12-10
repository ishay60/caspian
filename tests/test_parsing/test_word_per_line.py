"""A chord sheet copied as plain text from Nagnu: one chord or one word per line."""

import math

from caspian.models.input import ChordLyricsLine
from caspian.parsing.registry import FormatDetector, InputFormat, get_global_registry
from caspian.parsing.rtl_handler import rtl_chord_columns
from caspian.parsing.word_per_line import looks_like_word_per_line, word_per_line_to_inline

LRM = "‎"

# Same shape as a real Nagnu copy (2026-12-10): chords split words ("י" G "לד"),
# a chord carries an invisible LRM, chords with no words end a line, then a
# repeat mark and a row of bars, one cell per line. Words made up for the test.
PASTE = "\n".join([
    "Am", "שלום", "לך", "י", "G", "לד", "קטן",
    "Dm", "אני", "הול", "F", "ך", "הביתה", "E7", "עכשיו", "ו", "C", "מחר",
    f"C#{LRM}", "כש", "Bbm", "אחזור", "F", "E",
    "×2",
    "|", "G", "|", "Fmaj7", "|", "x4",
])


def _segments(line: ChordLyricsLine) -> list[tuple[str | None, str]]:
    """Python copy of the frontend's lineSegments (frontend/src/lib/leadSheet.ts)."""
    lyrics = line.lyrics
    chords = sorted(line.chords, key=lambda c: c[0])
    rtl = any("֐" <= ch <= "׿" for ch in lyrics)
    width = max([len(lyrics)] + [col + len(sym) for col, sym in chords])
    anchors = []
    for col, sym in chords:
        i = width - 1 - math.floor(col + (len(sym) - 1) / 2 + 0.5) if rtl else col
        i = max(0, min(i, len(lyrics)))
        if i < len(lyrics) and lyrics[i] == " ":
            while i < len(lyrics) and lyrics[i] == " ":
                i += 1
        elif i < len(lyrics):
            while i > 0 and lyrics[i - 1] != " ":
                i -= 1
        anchors.append((i, sym))
    if rtl:
        anchors.reverse()
    anchors.sort(key=lambda a: a[0])
    segs: list[tuple[str | None, str]] = []
    if not anchors or anchors[0][0] > 0:
        segs.append((None, lyrics[: anchors[0][0] if anchors else len(lyrics)]))
    for k, (i, sym) in enumerate(anchors):
        end = anchors[k + 1][0] if k + 1 < len(anchors) else len(lyrics)
        segs.append((sym, lyrics[i:end]))
    return segs


def test_detects_word_per_line_paste():
    assert looks_like_word_per_line(PASTE)
    assert not looks_like_word_per_line("Am G | שלום לך ילד קטן\nDm F | אני הולך הביתה")


def test_rebuilds_words_and_lines():
    assert word_per_line_to_inline(PASTE).split("\n") == [
        "[Am]שלום לך י[G]לד קטן",
        "[Dm]אני הול[F]ך הביתה [E7]עכשיו ו[C]מחר",
        "[C#]כש[Bbm]אחזור ×2 [F] [E]",
        "| G | Fmaj7 | x4",
    ]


def test_parsed_paste_keeps_chord_order_and_words():
    song = get_global_registry().parse(PASTE)
    vocal, bars = song.sections
    assert [c.symbol for c in vocal.chords] == [
        "Am", "G", "Dm", "F", "E7", "C", "C#", "Bbm", "F", "E",
    ]
    assert [ln.lyrics for ln in vocal.lines] == [
        "שלום לך ילד קטן", "אני הולך הביתה עכשיו ומחר", "כשאחזור ×2",
    ]
    # Each chord shows over the word it was on in the sheet
    assert _segments(vocal.lines[0]) == [("Am", "שלום לך "), ("G", "ילד קטן")]
    assert _segments(vocal.lines[1]) == [
        ("Dm", "אני "), ("F", "הולך הביתה "), ("E7", "עכשיו "), ("C", "ומחר"),
    ]
    assert bars.section_type == "instrumental"
    assert [c.symbol for c in bars.chords] == ["G", "Fmaj7"]
    assert bars.lines[0].lyrics == "×4"


def test_format_detection_still_website_paste():
    assert FormatDetector.detect(PASTE) == InputFormat.WEBSITE_PASTE


def test_rtl_columns_round_trip_through_the_play_view():
    lyrics = "היי, אני כבר לא תינוק"
    line = ChordLyricsLine(
        chords=rtl_chord_columns(lyrics, [(0, "Am"), (9, "Cmaj7"), (16, "F#m7b5"), (len(lyrics), "E")]),
        lyrics=lyrics,
    )
    assert _segments(line) == [
        ("Am", "היי, אני "), ("Cmaj7", "כבר לא "), ("F#m7b5", "תינוק"), ("E", ""),
    ]


def test_hebrew_inline_chords_land_on_their_words():
    # Pasting from Nagnu into Caspian sends this (the frontend reads the copied HTML)
    text = "פתיחה\n| Am | Dm |\n[Am]היי, אני כ[G]בר לא תינוק ×6\nשורה בלי אקורדים\n"
    song = get_global_registry().parse(text)
    intro, verse = song.sections
    assert intro.name == "intro" and [c.symbol for c in intro.chords] == ["Am", "Dm"]
    assert [c.symbol for c in verse.chords] == ["Am", "G"]
    assert _segments(verse.lines[0]) == [("Am", "היי, אני "), ("G", "כבר לא תינוק ×6")]
    assert verse.lines[1].lyrics == "שורה בלי אקורדים"


def test_rows_of_bars_under_one_label_stay_one_part():
    text = "מעבר\n| Am | Dm |\n| G | C |\n[Am]שלום לך\n"
    song = get_global_registry().parse(text)
    interlude, verse = song.sections
    assert interlude.name == "interlude"
    assert [c.symbol for c in interlude.chords] == ["Am", "Dm", "G", "C"]
    assert verse.name == "verse" and [c.symbol for c in verse.chords] == ["Am"]
