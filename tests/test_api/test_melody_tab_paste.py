"""Roadmap card "Pasted melody tab (single notes, no chord names) is rejected" (13 Dec 2026).

A tab with only single notes got 400 "We couldn't find any chords", so it could
not be shown or played. It now opens as a tab, in the key its notes suggest
(marked as a guess), like a tab page from search. Riff written for this test.
"""

from fastapi.testclient import TestClient

from caspian import api

RIFF = (
    "e|-----------------|-----------------|\n"
    "B|-----------------|-----------------|\n"
    "G|-----------------|-----------------|\n"
    "D|-----------------|-----------------|\n"
    "A|-----3-5---3-----|-----------------|\n"
    "E|-0-3-----3---0---|-0-3-5-3-0-------|\n"
)


def _post(text):
    return TestClient(api.app).post("/api/analyze", json={"text": text})


def test_a_single_note_riff_opens_as_a_tab():
    r = _post(RIFF)
    assert r.status_code == 200
    song = r.json()
    assert len(song["tabs"]) == 1 and len(song["tabs"][0]["events"]) == 12
    assert all(not s["chords"] for s in song["sections"])
    assert song["key_estimated"] is True
    assert song["chords_from_tab"] is False


def test_a_stated_key_is_kept_not_guessed():
    song = _post("key: E\n[Riff]\n" + RIFF).json()
    assert (song["key"]["root_name"], song["key_estimated"]) == ("E", False)


def test_text_with_no_chords_and_no_tab_is_still_refused():
    assert _post("just some words\nand more words").status_code == 400
