"""Guitar tab staves read as notes.

Tab conventions: https://www.fender.com/articles/techniques/how-to-read-tabs
(top line = 1st string, stacked numbers played together, h p b / \\),
https://www.musicradar.com/news/how-to-read-guitar-tab (x = muted).
Tunings: https://en.wikipedia.org/wiki/Guitar_tunings (E2 A2 D3 G3 B3 E4),
https://en.wikipedia.org/wiki/Bass_guitar_tuning (E1 A1 D2 G2).
"""

from pathlib import Path

from caspian.parsing.tab_reader import find_staves, midi_name, read_staff

FIXTURES = Path(__file__).parents[1] / "fixtures" / "paste"


def names(staff):
    return [[midi_name(n.midi) for n in ev.notes] for ev in staff.events]


def test_open_strings_in_standard_tuning():
    staff = read_staff([
        "e|-----0|",
        "B|----0-|",
        "G|---0--|",
        "D|--0---|",
        "A|-0----|",
        "E|0-----|",
    ])
    assert [midi_name(m) for m in staff.tuning] == ["E4", "B3", "G3", "D3", "A2", "E2"]
    assert names(staff) == [["E2"], ["A2"], ["D3"], ["G3"], ["B3"], ["E4"]]


def test_stacked_numbers_are_one_chord():
    # An open C major shape: x32010.
    staff = read_staff([
        "e|--0--|",
        "B|--1--|",
        "G|--0--|",
        "D|--2--|",
        "A|--3--|",
        "E|--x--|",
    ])
    assert len(staff.events) == 1
    assert sorted(names(staff)[0]) == sorted(["E4", "C4", "G3", "E3", "C3"])
    assert staff.events[0].muted_strings == [6]


def test_two_digit_frets_and_techniques():
    staff = read_staff([
        "e|-----------------|",
        "B|-----------------|",
        "G|--5h7p5--12/14---|",
        "D|-----------------|",
        "A|-----------------|",
        "E|-----------------|",
    ])
    assert names(staff) == [["C4"], ["D4"], ["C4"], ["G4"], ["A4"]]
    techniques = [ev.notes[0].technique for ev in staff.events]
    assert techniques == [None, "hammer-on", "pull-off", None, "slide up"]


def test_two_digit_fret_lines_up_with_a_note_under_it():
    staff = read_staff([
        "e|--12--|",
        "B|---13-|",
        "G|------|",
        "D|------|",
        "A|------|",
        "E|------|",
    ])
    assert len(staff.events) == 1


def test_bars():
    staff = read_staff([
        "e|--0--|--3--|",
        "B|-----|-----|",
        "G|-----|-----|",
        "D|-----|-----|",
        "A|-----|-----|",
        "E|-----|-----|",
    ])
    assert staff.bars == 2
    assert [ev.bar for ev in staff.events] == [0, 1]


def test_drop_d_from_labels():
    staff = read_staff([
        "e|----|",
        "B|----|",
        "G|----|",
        "D|----|",
        "A|----|",
        "D|-0--|",
    ])
    assert midi_name(staff.tuning[-1]) == "D2"
    assert names(staff) == [["D2"]]


def test_bass_staff():
    staff = read_staff([
        "G|-------|",
        "D|-------|",
        "A|-------|",
        "E|-0--3--|",
    ])
    assert [midi_name(m) for m in staff.tuning] == ["G2", "D2", "A1", "E1"]
    assert names(staff) == [["E1"], ["G1"]]


def test_ragged_staff_is_not_read():
    assert read_staff([
        "e|--0--------------|",
        "B|--1--|",
        "G|--0--|",
        "D|--2--|",
        "A|--3--|",
        "E|-----|",
    ]) is None


def test_tab4u_staves_and_repeat_mark():
    staves = find_staves((FIXTURES / "tab4u.txt").read_text(encoding="utf-8"))
    assert len(staves) == 2
    first, second = staves
    # B string, 7th fret = F#4; G string, 9th fret = E4.
    assert names(first)[:4] == [["F#4"], ["F#4"], ["F#4"], ["G#4"]]
    assert ["E4"] in names(first)
    # "|x2||" on the B string: play the staff twice; "x2" is not a fret.
    assert second.repeat == 2
    assert second.bars == 1
    assert all(n.fret != 2 for ev in second.events for n in ev.notes)


def test_giant_steps_tab_alone_gives_the_key_cycle():
    # A tab with no chord symbols: the chords come from its stacked notes.
    from fastapi.testclient import TestClient
    from caspian.api import app
    text = (Path(__file__).parents[1] / "fixtures" / "tabs" / "giant_steps_shapes.txt").read_text()
    body = TestClient(app).post("/api/analyze", json={"text": text}).json()
    assert body["chords_from_tab"] is True
    assert body["tabs"][0]["chords"] == ["Bmaj7", "D7", "Gmaj7", "Bb7", "Ebmaj7", "Am7", "D7"]
    section = body["sections"][0]
    assert section["key_cycle"]["keys"] == ["B", "G", "Eb"]
    d7 = section["chords"][1]
    assert (d7["symbol"], d7["local_numeral"], d7["local_key"]["root_name"]) == ("D7", "V7", "G")


def test_chord_sheet_with_tab_keeps_its_chords_and_adds_notes():
    from fastapi.testclient import TestClient
    from caspian.api import app
    text = (FIXTURES / "tab4u.txt").read_text(encoding="utf-8")
    body = TestClient(app).post("/api/analyze", json={"text": text}).json()
    assert body["chords_from_tab"] is False
    assert len(body["tabs"]) == 2
    first = body["tabs"][0]["events"][0]
    assert first["notes"] == ["F#4"] and first["degree"] == "1"   # F# minor tonic
    assert body["tabs"][0]["lines"][1].startswith("B||-7-7")


def test_muted_note_before_a_fret_is_not_a_repeat():
    staff = read_staff([
        "e|------|------|",
        "B|--3---|--6---|",
        "G|--4---|--7---|",
        "D|--4---|--6---|",
        "A|--x---|--x5--|",
        "E|--3---|--6---|",
    ])
    assert staff.repeat == 1


def test_giant_steps_tab_melody_sits_in_each_bars_key():
    # Every top note of the voicings is a chord tone of its chord, and in the
    # key that chord sits in (D7 and Am7 in G, Bb7 and Fm7 in Eb, F#7 in B).
    from fastapi.testclient import TestClient
    from caspian.api import app
    text = (Path(__file__).parents[1] / "fixtures" / "tabs" / "giant_steps_shapes.txt").read_text()
    body = TestClient(app).post("/api/analyze", json={"text": text}).json()
    fits = [tab["melody_fit"] for tab in body["tabs"]]
    assert sum(f["notes"] for f in fits) == 26
    assert all(f["in_key"] == f["notes"] == f["chord_tones"] and f["outside"] == [] for f in fits)
    d7 = body["tabs"][0]["events"][1]
    assert (d7["over_chord"], d7["melody"], d7["local_key"], d7["key_degree"], d7["chord_role"]) == (
        "D7", "A", "G major", "2", "5")


def test_melody_note_outside_the_key_is_named_over_its_chord():
    # Gmaj7, D7, then a lone Eb on top while D7 still sounds: b9 over D7, not in G major.
    from fastapi.testclient import TestClient
    from caspian.api import app
    text = "\n".join([
        "e|---------|------11--|---------|",
        "B|--3------|----------|--3------|",
        "G|--4------|--5-------|--4------|",
        "D|--4------|--4-------|--4------|",
        "A|---------|--5-------|---------|",
        "E|--3------|----------|--3------|",
    ])
    body = TestClient(app).post("/api/analyze", json={"text": text}).json()
    assert body["tabs"][0]["chords"] == ["Gmaj7", "D7", "Gmaj7"]
    fit = body["tabs"][0]["melody_fit"]
    assert fit["outside"] == ["Eb over D7 (bar 2, b9)"]
    assert (fit["notes"], fit["in_key"]) == (4, 3)


def test_each_column_knows_where_it_falls_in_its_bar():
    # Tabs carry no rhythm, but their spacing roughly shows long and short notes
    # (https://www.oocities.org/yesmusic/whatistab.htm); the player times notes by it.
    staff = read_staff([
        "e|-0-------|---3-----|",
        "B|---1-1---|---------|",
        "G|---------|-2-------|",
        "D|---------|---------|",
        "A|---------|---------|",
        "E|---------|---------|",
    ])
    assert [(ev.bar, ev.position) for ev in staff.events] == [
        (0, 0.0), (0, 0.25), (0, 0.5), (1, 0.0), (1, 0.25),
    ]


def test_a_staff_without_bar_lines_is_one_bar_by_its_spacing():
    staff = read_staff([
        "e|-----------------",
        "B|-7---------------",
        "G|---------7-------",
        "D|-----------------",
        "A|-----------------",
        "E|-----------------",
    ])
    assert [ev.position for ev in staff.events] == [0.0, 0.5]


# Staff spellings met on real Ultimate Guitar tab pages (2026-12-13); the tabs
# below are made up for the tests.

def test_colon_bars_and_no_string_names():
    # ":---" bars and no string names: six strings read as standard tuning.
    staff = read_staff([
        ":------0-:",
        ":-----0--:",
        ":----0---:",
        ":---0----:",
        ":--0-----:",
        ":-0------:",
    ])
    assert staff is not None
    assert names(staff) == [["E2"], ["A2"], ["D3"], ["G3"], ["B3"], ["E4"]]


def test_string_name_without_a_bar():
    staff = read_staff([
        "e--------0--",
        "B------0----",
        "G----0------",
        "D--0--------",
        "A-----------",
        "E-----------",
    ])
    assert staff is not None
    assert names(staff) == [["D3"], ["G3"], ["B3"], ["E4"]]


def test_a_note_after_the_last_bar_is_not_part_of_the_string():
    staff = read_staff([
        "e|-----0-|  let ring",
        "B|----0--|",
        "G|---0---|",
        "D|--0----|",
        "A|-0-----|",
        "E|0------|",
    ])
    assert staff is not None
    assert names(staff) == [["E2"], ["A2"], ["D3"], ["G3"], ["B3"], ["E4"]]


def test_run_together_two_digit_frets_are_split():
    # "1517" is frets 15 and 17 typed with no dash between them.
    staff = read_staff([
        "e|-1517-|",
        "B|------|",
        "G|------|",
        "D|------|",
        "A|------|",
        "E|------|",
    ])
    assert staff is not None
    assert [n.fret for ev in staff.events for n in ev.notes] == [15, 17]


def test_a_lyric_line_is_not_a_staff_line():
    from caspian.parsing.tab_reader import is_staff_line
    assert not is_staff_line("E - and the tide goes out again")
    assert not is_staff_line("A|  see the night heron fly  |")
    assert is_staff_line("e|--0--2--3--|")
