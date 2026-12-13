"""Which mode a song or section sounds in, from its chords.

Sources for each case:
- Modal schemas (Dorian/Lydian/Mixolydian/Aeolian shuttles and cadences):
  https://viva.pressbooks.pub/openmusictheory/chapter/modal-schemas/
- Hava Nagila, verse in G Phrygian dominant, G Cm G Fm G:
  https://www.hooktheory.com/theorytab/view/abraham-zevi-idelsohn/hava-nagila
- Phrygian Em–F (Iron Maiden, "Remember Tomorrow"):
  https://www.dummies.com/art-center/music/guitar/how-to-play-the-guitar-in-phrygian-mode/
- Ehud Banai chord progressions are the chords on Tab4u
  (הכוכב של מחוז גוש דן: tab4u.com/tabs/songs/308, במסעדה פרסית: /74917);
  the mode is what those chords make by the definitions above. No published
  modal analysis of these songs was found (searched 13 Dec 2026).
"""

import pytest

from caspian.analysis.analyzer import analyze_song
from caspian.analysis.modes import detect_mode
from caspian.models.input import SectionInput, SongInput
from caspian.models.key import Key
from caspian.parsing.chord_parser import parse_chord


def song(key, mode, *sections):
    return analyze_song(SongInput(key=key, key_mode=mode, sections=[
        SectionInput(name=f"S{i}", chords=[{"symbol": c} for c in s.split()])
        for i, s in enumerate(sections)]))


def read(key, mode, chords):
    m = detect_mode([parse_chord(c) for c in chords.split()], Key.from_name(key, mode))
    return m and (m.tonic_name, m.mode)


@pytest.mark.parametrize("key, mode, chords, expected", [
    # Hava Nagila: a sheet in C minor is G Freygish (the minor key's V is home).
    ("C", "natural_minor", "G Cm G Fm G G Cm G Fm G", ("G", "phrygian_dominant")),
    ("G", "major", "G Cm G Fm G G Cm G Fm G", ("G", "phrygian_dominant")),
    # F -> E again and again with Dm: E Freygish inside an A minor song.
    ("A", "natural_minor", "F E E Dm F E E Dm", ("E", "phrygian_dominant")),
    ("E", "natural_minor", "Em F Em F Em F Em", ("E", "phrygian")),
    ("A", "natural_minor", "Am G F G Am G F G Am", ("A", "aeolian")),            # Aeolian shuttle
    ("C", "major", "C D C D C D C", ("C", "lydian")),                            # Lydian shuttle
    ("C", "major", "C D F C C D F C", ("C", "lydian")),                          # Lydian cadence
    ("A", "natural_minor", "Am7 D7 Am7 D7 Am7 D7 Am7 D7", ("A", "dorian")),     # Dorian shuttle
    ("D", "major", "D C G D C G D C G D C G F C D C G D C G", ("D", "mixolydian")),
])
def test_reads_mode(key, mode, chords, expected):
    assert read(key, mode, chords) == expected


@pytest.mark.parametrize("key, mode, chords", [
    ("C", "major", "C G Am F C G Am F"),                 # plain major
    ("A", "natural_minor", "Am Dm E7 Am Dm E7 Am"),      # harmonic minor: major V
    ("A", "natural_minor", "Am G F E Am G F E"),         # Andalusian loop stays A minor
    ("F", "natural_minor", "Fm C7 Fm C7 C7 Bbm Bbm C7 Bbm C7 Fm"),  # כולם יודעים: C7 is V of Fm
    ("C", "major", "C D7 G C C D7 G C"),                 # V/V, not Lydian
    ("C", "major", "C D G C C D G C"),                   # II going on to V
    ("Bb", "natural_minor", "Gb Fm Bbm Ab"),             # too few chords to say
    ("G", "natural_minor", "Gm D Gm D Eb F Bb Gm D Gm"), # היום: major V, so not Aeolian
    ("A", "major", "A7/G Dm/F A7/C# Dm/B A A7/G Dm/F A7/C# Dm/B A"),  # I–iv in major (gospel), not Freygish
    # i–bVII–bVI–V7 resolving to i (Master of Puppets' bridge): E minor, not B Freygish
    ("E", "natural_minor", "Em D Cadd9 B7 B7/D# Em D Cadd9 B7 B7/D# Em D Cadd9 B7 B7/D#"),
    # Take On Me's bridge: two G (bVII) against five E (V) is borrowed colour in A major
    ("A", "major", "C#m G C#m G Bm E Bm E Bm E A D D/C# Bm E Bm E"),
])
def test_plain_keys_have_no_mode(key, mode, chords):
    assert read(key, mode, chords) is None


def test_song_mode_and_signature_chords():
    # הכוכב של מחוז גוש דן (Tab4u chords): G minor with F and Eb, never D major.
    a = song("Gm", "", "Gm F Gm Eb F Gm Bb", "F Gm F Bb Gm F Bb Gm Gm F Eb", "Gm F Eb Gm")
    assert a.mode is not None and (a.mode.tonic_name, a.mode.mode) == ("G", "aeolian")
    marked = {ca.chord.symbol for s in a.sections for ca in s.chords if ca.mode_signature == "aeolian"}
    assert marked == {"F", "Eb"}
    # The sections share the song's mode: none names its own.
    assert all(s.mode is None for s in a.sections)


def test_section_with_its_own_mode():
    # במסעדה פרסית (Tab4u chords): an A minor song with a section on F -> E.
    a = song("Am", "", "Am F Dm Am F Am Am Dm F Am E Dm", "F E E Dm F E E Dm", "Am G Am Am G Am")
    assert a.mode is None
    s = a.sections[1]
    assert s.mode is not None and (s.mode.tonic_name, s.mode.mode) == ("E", "phrygian_dominant")
    assert [ca.chord.symbol for ca in s.chords if ca.mode_signature] == ["F", "Dm", "F", "Dm"]
    assert a.sections[0].mode is None


def test_modal_color_unchanged_for_mixolydian():
    a = song("D", "major", "D C G D C G D C G D C G F C D C G D C G")
    assert a.modal_color == "mixolydian"
    assert a.mode.mode == "mixolydian" and a.mode.signature == "bVII"
    assert {ca.chord.symbol for ca in a.sections[0].chords if ca.mode_signature} == {"C"}


def test_api_serializes_mode():
    from fastapi.testclient import TestClient
    from caspian.api import app
    client = TestClient(app)
    r = client.post("/api/analyze", json={"text": "[Verse]\nG Cm G Fm G\nG Cm G Fm G\n"}).json()
    assert r["mode"]["mode"] == "phrygian_dominant" and r["mode"]["tonic_name"] == "G"
    assert any(c["mode_signature"] == "phrygian_dominant" for c in r["sections"][0]["chords"])
