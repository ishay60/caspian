"""Project notes: D major in A minor was labelled 'V/VII' 52 times in יום שישי חזר
though it never goes to G; it's the IV borrowed from Dorian."""

from caspian.analysis.analyzer import analyze_song
from caspian.parsing.registry import get_global_registry


def analysed(text):
    a = analyze_song(get_global_registry().parse(text))
    return [c for s in a.sections for c in s.chords]


def test_major_triad_that_doesnt_resolve_is_borrowed_not_secondary():
    d = analysed("key: Am\n[verse]\nAm D Am C D D Am")[1]
    assert d.secondary_dominant is None
    assert any(i.type == "borrowed" and "Dorian" in i.detail for i in d.interpretations)


def test_major_triad_that_resolves_is_a_secondary_dominant_even_after_repeats():
    b = analysed("key: Am\n[verse]\nAm B B Em")[1]
    assert b.secondary_dominant == "V/v"


def test_dominant_seventh_keeps_its_label_without_resolving():
    b7 = analysed("key: Am\n[verse]\nAm B7 Am")[1]
    assert b7.secondary_dominant == "V7/v"


def test_dorian_four_seven_needs_to_resolve():
    # Am7 D7 Am7 is the Dorian vamp of "Oye Como Va", not V7/VII
    # (https://ethanhein.com/wp/2021/oye-como-va/).
    d7 = analysed("key: Am\n[verse]\nAm D7 Am")[1]
    assert d7.secondary_dominant is None


def test_yom_shishi_d_is_not_v_of_vii():
    from pathlib import Path
    text = (Path(__file__).parents[2] / "examples" / "yom_shishi.txt").read_text(encoding="utf-8")
    assert not any(c.chord.symbol == "D" and c.secondary_dominant for c in analysed(text))
