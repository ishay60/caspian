"""Music errors found in the second (deeper) audit of caspian.fly.dev, Dec 13 2026."""

from caspian.analysis.analyzer import analyze_song
from caspian.models.input import ChordInput, SectionInput, SongInput


def _section(prog: str, key: str = "", mode: str = ""):
    song = SongInput(title="t", artist="a", key=key, key_mode=mode, sections=[
        SectionInput(name="A", chords=[ChordInput(symbol=c) for c in prog.split()]),
    ])
    return analyze_song(song).sections[0].chords


def _chord(chords, symbol):
    return next(c for c in chords if c.chord.symbol == symbol)


def test_backdoor_dominant_is_not_deceptive():
    # Misty (Eb): Abm7 Db7 Ebmaj7 is the backdoor ii-V (iv7 bVII7 I),
    # https://en.wikipedia.org/wiki/Backdoor_progression
    chords = _section("Ebmaj7 Bbm7 Eb7 Abmaj7 Abm7 Db7 Ebmaj7 Cm7 Fm7 Bb7 Ebmaj7", "Eb", "major")
    db7 = _chord(chords, "Db7")
    assert db7.deceptive_resolution is None
    assert any(i.type == "backdoor_dominant" for i in db7.interpretations)
    # Stella by Starlight (Bb): Ab7 -> Bbmaj7.
    chords = _section("Em7b5 A7b9 Cm7 F7 Fm7 Bb7 Ebmaj7 Ab7 Bbmaj7", "Bb", "major")
    assert _chord(chords, "Ab7").deceptive_resolution is None


def test_real_deceptive_cadences_still_flagged():
    chords = _section("C F G7 Am F G7 C", "C", "major")
    assert _chord(chords, "G7").deceptive_resolution is not None  # first G7 -> Am
    # Summertime (E minor): B7 -> C7 is V7 -> VI.
    chords = _section("Em Am Em B7 C7 B7 Em", "E", "natural_minor")
    assert _chord(chords, "B7").deceptive_resolution is not None


def test_a_chord_with_no_approach_does_not_start_a_key_mid_section():
    # Michelle (UG, E shapes) showed 45 one-chord "key areas" in one section:
    # every C, Am and E chord started a new key with no V7 or ii-V before it.
    prog = ("E Am C D C B7 C B7 E Am C D C B7 C B7 Em E7 Am G C B7 Em E7 Am G C B7 E")
    song = SongInput(title="t", artist="a", key="", key_mode="", sections=[
        SectionInput(name="A", chords=[ChordInput(symbol=c) for c in prog.split()]),
    ])
    areas = analyze_song(song).sections[0].key_areas
    assert all(a.approach != "none" or a.start == 0 for a in areas)
    assert len(areas) <= 6
