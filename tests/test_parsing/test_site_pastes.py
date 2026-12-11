"""Chord sheets pasted from chord websites, one fixture per site.

The fixtures in tests/fixtures/paste/ keep the shape each site's copy has
(line breaks, spacing, invisible characters, labels, repeat marks), as seen
on the live sites on 2026-12-10; docs/paste-formats.md says how each was
checked. Amazing Grace is in the public domain; the Hebrew sheets keep
Tab4u's and Negina's layout with made-up words.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from caspian.parsing.paste_cleanup import clean_paste
from caspian.parsing.registry import get_global_registry

FIXTURES = Path(__file__).parent.parent / "fixtures" / "paste"


def _parse(name: str):
    text = (FIXTURES / name).read_text(encoding="utf-8")
    return get_global_registry().parse(text)


def _lines(song):
    return [(line.lyrics.strip(), [sym for _, sym in line.chords]) for s in song.sections for line in s.lines]


class TestCleanPaste:
    def test_crlf_and_spacer_lines(self):
        assert clean_paste("[Verse 1]\r\n F\r\nWords\r\n \r\n[Verse 2]") == "[Verse 1]\n F\nWords\n \n[Verse 2]"

    def test_no_break_spaces_become_spaces(self):
        assert clean_paste("F#m\u00a0\u00a0A\nשלום\u00a0לך") == "F#m  A\nשלום לך"

    def test_music_symbols(self):
        # Chordify: flats, sharps, subscript m, superscript numbers
        assert clean_paste("E♭ B♭⁷ Gₘ F♯ 𝄽") == "Eb Bb7 Gm F# "

    def test_tab_staves_and_play_button_text(self):
        text = ("פתיחה:נגן טאב\n\n  F#m   C#m\ne||---------------|\nB||-7-7--7---9-7--|\n"
                "G|--------9-6-6--|--||\nB|-7-7--7---9-7---|x2||\n\nשלום")
        assert clean_paste(text) == "פתיחה:\n\n  F#m   C#m\n\nשלום"

    def test_negina_hold_marks(self):
        assert clean_paste("→\nרים****\n*\n*****אני") == "רים\n\nאני"

    def test_bracketed_instrumental(self):
        assert clean_paste("\u200b( F  Dm  Bb  C )") == "F  Dm  Bb  C"


class TestUltimateGuitar:
    def test_sections_and_rows(self):
        song = _parse("ultimate_guitar.txt")
        assert [s.name for s in song.sections] == ["Verse 1", "Verse 2", "Verse 5"]
        assert _lines(song)[0] == ("Amazing Grace, how sweet the sound,", ["F", "Bb/F", "F"])


class TestCifraClub:
    def test_zero_width_spaces_and_instrumental_run(self):
        song = _parse("cifra_club.txt")
        lines = _lines(song)
        assert lines[0] == ("Amazing grace! How sweet the sound", ["F", "Dm", "Bb", "F"])
        # "( F  Dm  Bb  C )" between verses is played, not printed as words
        assert all("(" not in lyrics for lyrics, _ in lines)
        chords = [c.symbol for c in song.sections[0].chords]
        assert len(chords) == 41


class TestAZChords:
    def test_notes_above_the_song_are_left_out(self):
        song = _parse("azchords.txt")
        lines = _lines(song)
        assert lines[0] == ("Amazing Grace, how sweet the sound,", ["E", "A", "E"])
        assert all("=>" not in lyrics for lyrics, _ in lines)


@pytest.mark.parametrize("name", ["songsterr.txt", "chordie.txt"])
class TestChordBoxSites:
    def test_lyric_lines_are_rebuilt(self, name):
        lines = [ln for ln in _lines(_parse(name)) if ln[1]]
        assert lines[0] == ("Amazing Grace, how sweet the sound,", ["E", "A", "E"])
        assert lines[1] == ("That saved a wretch like me.", ["B7"])
        assert ("And Grace, my fears relieved.", ["B7"]) in lines


class TestChordify:
    def test_chord_list_in_rows_of_four(self):
        song = _parse("chordify.txt")
        rows = [chords for _, chords in _lines(song)]
        assert rows[0] == ["Eb", "Eb5", "Eb", "Eb5"]
        assert rows[-2:] == [["Eb", "Ab", "Eb", "Gm"], ["Bb", "Fm", "Eb"]]
        assert all(len(r) <= 4 for r in rows)


class TestTab4u:
    def test_blocks_labels_and_named_parts(self):
        song = _parse("tab4u.txt")
        names = [s.name for s in song.sections]
        assert names == ["פתיחה", "", "", "פזמון", "פזמון x2", "מעבר כמו הפתיחה", "", "פזמון x2", "סיום"]
        by_name = {s.name: s for s in song.sections}
        # "פזמון x2" is the chorus written out again; "מעבר כמו הפתיחה" is the intro
        assert [ln.lyrics for ln in by_name["פזמון x2"].lines] == [ln.lyrics for ln in by_name["פזמון"].lines]
        assert [c.symbol for c in by_name["מעבר כמו הפתיחה"].chords] == ["F#m", "C#m", "F#m", "C#m"]
        assert [c.symbol for c in by_name["סיום"].chords] == ["F#m", "F#m", "A", "F#m"]

    def test_chords_over_hebrew_words(self):
        song = _parse("tab4u.txt")
        first = song.sections[1].lines[0]
        assert first.lyrics.strip() == "הנה   בא הבוקר"
        assert [sym for _, sym in first.chords] == ["F#m", "A", "C#m"]

    def test_repeat_mark_stays_with_its_line(self):
        song = _parse("tab4u.txt")
        assert any(ln.lyrics.endswith("x4") for s in song.sections for ln in s.lines)


class TestNegina:
    def test_plain_text_copy(self):
        song = _parse("negina.txt")
        assert [s.name for s in song.sections] == ["intro", "verse", "chorus"]
        assert [c.symbol for c in song.sections[0].chords] == ["D(add2)", "F#m7", "G(add2)", "Gm6"]
        words = " ".join(ln.lyrics for ln in song.sections[1].lines)
        assert "*" not in words and "החלון" in words and "שר" in words

    def test_text_read_from_the_copied_html(self):
        # What the frontend makes of Negina's copied HTML (chordHtmlPaste.ts)
        song = _parse("negina_from_html.txt")
        assert [s.name for s in song.sections] == ["intro", "verse", "chorus"]
        assert _lines(song)[2] == ("אל החלון של הבית", ["G(add2)"])
