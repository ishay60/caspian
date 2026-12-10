"""Section keys, line clichés, harmonic function, cadences and chromatic mediants.

The reference song is Bowie's "Life On Mars?", as 12tone analyses it in
"Understanding 'Life On Mars?'" (youtu.be/pY27JurC1Y0): verse in F, chorus in
Bb, line clichés throughout, chromatic mediants (Ab, Db against F), a minor
plagal cadence (Ebm7 → Bb).
"""

from pathlib import Path

from caspian.analysis.analyzer import analyze_song
from caspian.analysis.chromatic_mediant import chromatic_mediant_interpretation
from caspian.analysis.harmonic_function import detect_cadences, harmonic_function
from caspian.analysis.key_detector import detect_section_key
from caspian.analysis.line_cliche import detect_line_cliches
from caspian.analysis.modulation import describe_key_change, key_relation
from caspian.analysis.roman_numerals import assign_roman_numeral
from caspian.api import _serialize_analysis
from caspian.analysis.llm_analysis import compact_analysis
from caspian.models.key import Key
from caspian.parsing.chord_parser import parse_chord
from caspian.parsing.registry import get_global_registry

FIXTURE = Path(__file__).parent.parent / "fixtures" / "life_on_mars_ug_paste.txt"

F = Key.from_name("F", "major")
Bb = Key.from_name("Bb", "major")
C = Key.from_name("C", "major")
Am = Key.from_name("A", "natural_minor")


def chords(s: str):
    return [parse_chord(x) for x in s.split()]


def _life_on_mars():
    return analyze_song(get_global_registry().parse(FIXTURE.read_text()))


# --- line clichés ---

def test_life_on_mars_verse_cliche():
    found = detect_line_cliches(chords("F Am Cm/Eb D7 Gm Bb C7"))
    assert len(found) == 1
    lc = found[0]
    assert lc.direction == "descending"
    assert lc.notes == [5, 4, 3, 2]  # F E Eb D
    assert lc.chord_symbols == ["F", "Am", "Cm/Eb", "D7"]
    assert lc.held_tones == [0]  # C


def test_classic_minor_cliche():
    # The bass-line form, Am Am/G# Am/G Am/F#; slash basses count as chord tones.
    lc, = detect_line_cliches(chords("Am Am/G# Am/G Am/F#"))
    assert lc.notes == [9, 8, 7, 6]  # A G# G F#
    assert set(lc.held_tones) == {0, 4}


def test_ascending_cliche_with_augmented():
    lc, = detect_line_cliches(chords("Ab Eaug Fm Ab7"))
    assert lc.direction == "ascending"
    assert lc.notes == [3, 4, 5, 6]  # Eb E F Gb


def test_no_cliche_when_everything_moves():
    # C–Db–D climbs over a held Bb, but Ebm7 → Bb changes three notes at once.
    assert detect_line_cliches(chords("Cm7 Ebm7 Bb Eb")) == []
    assert detect_line_cliches(chords("C G Am F")) == []


def test_repeated_progression_reports_cliche_once():
    assert len(detect_line_cliches(chords("F Am Cm/Eb D7 Gm Bb C7 F Am Cm/Eb D7 Gm Bb C7"))) == 1


# --- section keys and modulation ---

def test_section_keys_in_life_on_mars():
    a = _life_on_mars()
    keys = {s.name: (s.key.root_name, s.key.mode) for s in a.sections}
    assert keys["Verse 1"] == ("F", "major")
    assert keys["Chorus"] == ("Bb", "major")


def test_chorus_numerals_are_in_bb():
    chorus = next(s for s in _life_on_mars().sections if s.name == "Chorus")
    numerals = [c.roman_numeral for c in chorus.chords[:4]]
    assert numerals == ["I", "IV", "vi7", "bVI+"]
    assert chorus.key_change is not None


def test_return_to_f_pivots_on_bb():
    bridge = next(s for s in _life_on_mars().sections if s.name == "Bridge")
    kc = bridge.key_change
    assert (kc.from_key.root_name, kc.to_key.root_name) == ("Bb", "F")
    assert kc.relation == "dominant"
    assert (kc.pivot_symbol, kc.pivot_from_numeral, kc.pivot_to_numeral) == ("Bb/F", "I", "IV")


def test_relative_minor_is_not_a_key_change():
    assert detect_section_key(chords("Am F C G Am F G Am"), C) == C


def test_short_section_keeps_song_key():
    assert detect_section_key(chords("Eb Ab Bb"), C) == C


def test_key_relations():
    assert key_relation(F, Bb) == "subdominant"
    assert key_relation(Bb, F) == "dominant"
    assert key_relation(C, Am) == "relative"
    assert key_relation(F, Key.from_name("Ab", "major")) == "chromatic_mediant"
    assert key_relation(C, Key.from_name("C", "natural_minor")) == "parallel"


def test_pivot_found_at_seam():
    kc = describe_key_change(F, Bb, chords("F C7 Gm"), chords("Eb F Bb"))
    assert kc.pivot_symbol == "Gm"
    assert (kc.pivot_from_numeral, kc.pivot_to_numeral) == ("ii", "vi")


# --- harmonic function ---

def test_functions_in_major():
    fn = [harmonic_function(c, F) for c in chords("F Am Gm Bb C7 Edim")]
    assert fn == ["tonic", "tonic", "subdominant", "subdominant", "dominant", "dominant"]


def test_minor_v_borrowed_is_subdominant():
    # No leading tone (A), so no pull home: 12tone hears Fm in Bb as subdominant.
    assert harmonic_function(parse_chord("Fm"), Bb) == "subdominant"
    assert harmonic_function(parse_chord("Ab"), C) == "subdominant"  # bVI


def test_secondary_dominant_is_dominant():
    assert harmonic_function(parse_chord("D7"), F, "V7/ii") == "dominant"


# --- cadences ---

def test_cadence_types():
    types = [c.type for c in detect_cadences(chords("C7 F Bb F Bbm F"), F)]
    assert types == ["authentic", "plagal", "minor_plagal"]


def test_half_cadence_at_end():
    cad = detect_cadences(chords("F Gm Bb C7"), F)
    assert [c.type for c in cad] == ["half"]


def test_picardy_third():
    cad, = detect_cadences(chords("Am E7 A"), Am)
    assert "Picardy" in cad.numerals


def test_minor_plagal_in_life_on_mars_chorus():
    chorus = next(s for s in _life_on_mars().sections if s.name == "Chorus")
    assert any(c.type == "minor_plagal" and c.detail.startswith("Ebm7 → Bb") for c in chorus.cadences)


# --- chromatic mediants ---

def test_ab_is_chromatic_mediant_of_f_tonic():
    i = chromatic_mediant_interpretation(parse_chord("Ab"), None, F, is_diatonic=False)
    assert i is not None and "tonic F" in i.detail and "sharing only C" in i.detail


def test_diatonic_mediant_is_not_chromatic():
    # F → Am shares two notes (A, C).
    assert chromatic_mediant_interpretation(parse_chord("Am"), parse_chord("F"), F, True) is None


def test_mediant_of_previous_chord():
    i = chromatic_mediant_interpretation(parse_chord("E"), parse_chord("C"), C, is_diatonic=False)
    assert i is not None and "of C" in i.detail


# --- numeral spelling ---

def test_borrowed_roots_are_flat_in_major():
    assert assign_roman_numeral(parse_chord("Ab"), Bb) == "bVII"
    assert assign_roman_numeral(parse_chord("Gb"), Bb) == "bVI"
    assert assign_roman_numeral(parse_chord("Db"), Bb) == "bIII"
    assert assign_roman_numeral(parse_chord("Eb"), F) == "bVII"


def test_leading_tone_diminished_is_sharp():
    assert assign_roman_numeral(parse_chord("F#dim7"), F) == "#i°7"
    assert assign_roman_numeral(parse_chord("F#dim"), C) == "#iv°"


def test_neapolitan_in_minor_is_flat():
    assert assign_roman_numeral(parse_chord("Bb"), Am) == "bII"


# --- API and AI write-up ---

def test_api_and_digest_carry_new_findings():
    data = _serialize_analysis(_life_on_mars()).model_dump()
    chorus = next(s for s in data["sections"] if s["name"] == "Chorus")
    assert chorus["key"]["root_name"] == "Bb"
    assert chorus["chords"][0]["harmonic_function"] == "tonic"
    verse = data["sections"][0]
    assert verse["line_cliches"][0]["notes"] == ["F", "E", "Eb", "D"]
    digest = compact_analysis(data)
    d_chorus = next(s for s in digest["sections"] if s["name"] == "Chorus")
    assert d_chorus["key"] == "Bb major"
    assert "iv–I" in " ".join(d_chorus["cadences"])
    assert digest["sections"][0]["line_cliches"][0].startswith("descending F-E-Eb-D over held C")
    assert digest["sections"][0]["chords"][0] == "F=I:T"
