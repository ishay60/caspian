"""Project notes (known issue): E major in A minor was labelled 'V/i' secondary
dominant and 'borrowed' 3 times. The major V is the minor key's own dominant."""

from caspian.analysis.analyzer import analyze_song
from caspian.parsing.registry import get_global_registry


def chords(text):
    a = analyze_song(get_global_registry().parse(text))
    return {c.chord.symbol: c for c in a.sections[0].chords}


def test_major_v_in_minor_is_the_dominant_not_secondary_or_borrowed():
    c = chords("key: Am\n[verse]\nAm Dm E7 Am E Am")
    for sym in ("E", "E7"):
        assert c[sym].secondary_dominant is None
        assert c[sym].is_diatonic
        assert not any(i.type in ("secondary_dominant", "borrowed") for i in c[sym].interpretations)
        assert any("harmonic minor" in i.detail for i in c[sym].interpretations)


def test_real_secondary_dominants_and_deceptive_v_still_show():
    c = chords("key: Am\n[verse]\nAm B7 E7 F")
    # B7 -> E7: E7 is the major dominant (labelled V7), so B7 is V7/V.
    assert c["B7"].secondary_dominant == "V7/V"
    assert c["E7"].deceptive_resolution  # E7 -> F is still deceptive


def test_major_key_is_unchanged():
    c = chords("key: C\n[verse]\nC A7 Dm G7 C")
    assert c["A7"].secondary_dominant == "V7/ii"
    assert c["G7"].is_diatonic and c["G7"].secondary_dominant is None
