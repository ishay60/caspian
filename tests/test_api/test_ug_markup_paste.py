"""Roadmap card "Explicit chord markers, like UG's [ch]Am[/ch]" (13 Dec 2026).

Pasting UG's own markup gave sections named "ch]Am[/ch ..." with no chords.
Only text inside [ch]...[/ch] is a chord, so it is now read with the same
reader as a searched UG song. Words: Amazing Grace (public domain).
"""

from fastapi.testclient import TestClient

from caspian import api

UG_MARKUP = (
    "[Verse 1]\n"
    "[ch]G[/ch]              [ch]C[/ch]       [ch]G[/ch]\n"
    "Amazing grace, how sweet the sound\n"
    "[ch]G[/ch]                      [ch]D[/ch]\n"
    "That saved a wretch like me\n"
    "\n"
    "[Verse 2]\n"
    "[tab][ch]G[/ch]          [ch]G7[/ch]        [ch]C[/ch]      [ch]G[/ch]\n"
    "I once was lost, but now am found[/tab]\n"
)


def test_ug_markup_paste_reads_the_marked_chords():
    r = TestClient(api.app).post("/api/analyze", json={"text": UG_MARKUP})
    assert r.status_code == 200
    sections = r.json()["sections"]
    assert [(s["name"], [c["symbol"] for c in s["chords"]]) for s in sections] == [
        ("Verse 1", ["G", "C", "G", "G", "D"]),
        ("Verse 2", ["G", "G7", "C", "G"]),
    ]


def test_a_paste_with_nothing_to_show_says_so():
    r = TestClient(api.app).post("/api/analyze", json={"text": "[Verse]\n[ch]x[/ch] words only"})
    assert r.status_code == 400
