"""Live (2026-12-02): in D minor the Substitutions panel offered 'A#' and 'D#7'."""

from caspian.substitution.engine import suggest_substitutions


def test_d_minor_subs_are_spelled_with_flats():
    symbols = [s.symbol for s in suggest_substitutions("A7", "D", "natural_minor")]
    assert "Eb7" in symbols  # tritone sub of A7
    assert not any(s.startswith(("D#", "A#")) for s in symbols)
    assert "C#dim" in symbols  # the leading-tone chord keeps its sharp


def test_bb_in_d_minor_is_not_a_sharp():
    symbols = [s.symbol for s in suggest_substitutions("Gm", "D", "natural_minor")]
    assert "Bb" in symbols  # relative major of iv
    assert not any(s.startswith("A#") for s in symbols)
