"""Correcting a fetched sheet (roadmap card 'Let users correct a fetched sheet and save it').

/api/fetch-sheet now also returns the sheet as paste-box text. The user fixes a
wrong chord in that text and analyzes it; the library keeps their text. So the
text, analyzed as a paste, must give the same song as the fetched page: the
same title, chords, words under the chords, capo and tab staves. Checked on
every saved Tab4u and Ultimate Guitar page in the fixtures.
"""

from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from caspian import api
from caspian.analysis.analyzer import analyze_song
from caspian.sources.cache import DiskCache
from caspian.sources.converter import convert_raw_to_song_input, raw_to_editable_text
from caspian.sources.tab4u import parse_song_page
from caspian.sources.ultimate_guitar import parse_tab_page

FIXTURES = Path(__file__).parents[1] / "sources" / "fixtures"
TAB4U = "https://www.tab4u.com/tabs/songs/1.html"
UG = "https://tabs.ultimate-guitar.com/tab/x/y-chords-1"
PAGES = [
    ("tab4u/1270_ani_ohev_otach.html", parse_song_page, TAB4U),
    ("tab4u/2760_let_it_be.html", parse_song_page, TAB4U),
    ("tab4u/71588_yom_shishi_chazar.html", parse_song_page, TAB4U),
    ("tab4u/lakachta_et_yadi.html", parse_song_page, TAB4U),
    ("ug/america-chords-1830320.html", parse_tab_page, UG),
    ("ug/hallelujah-chords-64977.html", parse_tab_page, UG),
    ("ug/let-it-be-chords-17427.html", parse_tab_page, UG),
    ("ug/strawberry-fields-forever-chords-728419.html", parse_tab_page, UG),
    ("ug/wonderwall-chords-39144.html", parse_tab_page, UG),
]


def _sung_lines(sections):
    """(words, chords over them) for each line with words; RLM marks don't count."""
    return [(ln["lyrics"].replace("‏", "").strip(), [c[1] for c in ln["chords"]])
            for s in sections for ln in (s.get("lines") or []) if ln["lyrics"].strip()]


@pytest.mark.parametrize("page, parse, url", PAGES, ids=[p[0] for p in PAGES])
def test_the_sheet_text_reads_back_as_the_same_song(page, parse, url):
    raw = parse((FIXTURES / page).read_text(encoding="utf-8"), url)
    fetched = api._serialize_analysis(analyze_song(convert_raw_to_song_input(raw))).model_dump()
    fetched_tabs = api._section_tabs(raw, None)

    r = TestClient(api.app).post("/api/analyze", json={"text": raw_to_editable_text(raw)})
    assert r.status_code == 200, r.text
    pasted = r.json()

    assert (pasted["title"], pasted["artist"]) == (raw.title, raw.artist)
    assert pasted["key"]["root_name"] == fetched["key"]["root_name"]
    want = [[c["symbol"] for c in s["chords"]] for s in fetched["sections"] if s["chords"]]
    got = [[c["symbol"] for c in s["chords"]] for s in pasted["sections"] if s["chords"]]
    assert got == want  # same sections, same chords, Tab4u spellings included (Bsus7 -> B7sus4)
    assert [s["name"] for s in pasted["sections"] if s["chords"]] == \
        [s["name"] for s in fetched["sections"] if s["chords"]]
    assert _sung_lines(pasted["sections"]) == _sung_lines(fetched["sections"])
    assert pasted["capo"] == raw.capo
    assert len(pasted["tabs"]) == len(fetched_tabs)


def test_chord_diagram_rows_are_left_out():
    # Tab4u's "Dm/F:   **3231" rows say how to finger a chord; they aren't chords of the song.
    raw = parse_song_page((FIXTURES / "tab4u/lakachta_et_yadi.html").read_text(encoding="utf-8"), TAB4U)
    assert "**3231" in "\n".join(raw.sections[0].lines)
    assert "**3231" not in raw_to_editable_text(raw)


def test_a_corrected_chord_is_kept():
    raw = parse_tab_page((FIXTURES / "ug/wonderwall-chords-39144.html").read_text(encoding="utf-8"), UG)
    text = raw_to_editable_text(raw).replace("Em7   G   Dsus4   A7sus4", "Em7   G   D       A7sus4", 1)
    pasted = TestClient(api.app).post("/api/analyze", json={"text": text}).json()
    assert [c["symbol"] for c in pasted["sections"][0]["chords"]] == ["Em7", "G", "D", "A7sus4"]


def test_fetch_sheet_returns_the_text(tmp_path):
    raw = parse_tab_page((FIXTURES / "ug/wonderwall-chords-39144.html").read_text(encoding="utf-8"), UG)
    with patch.object(api, "cache", DiskCache(tmp_path)), \
         patch.object(api.UltimateGuitarSource, "fetch", AsyncMock(return_value=raw)):
        r = TestClient(api.app).get("/api/fetch-sheet", params={"url": UG},
                                    headers={"Fly-Client-IP": "correct-sheet-test"})
    assert r.status_code == 200
    text = r.json()["input_text"]
    assert text.startswith("title: Wonderwall\nartist: Oasis\nkey: Em\nCapo 2\n")
    assert "[Verse 1]\nEm7      G\nToday is gonna be the day" in text


def test_a_section_with_no_name_stays_its_own_section():
    text = "title: t\nartist: a\n\n[Intro]\nAm D\n\n[ ]\n  D   Am\nwords here\n\n[Bridge]\nD Am\n"
    pasted = TestClient(api.app).post("/api/analyze", json={"text": text}).json()
    assert [s["name"] for s in pasted["sections"]] == ["Intro", "", "Bridge"]
