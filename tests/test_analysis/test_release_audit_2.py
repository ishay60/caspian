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


def test_dorian_four_seven_is_not_a_secondary_dominant():
    # Oye Como Va: Am7 D7 is A Dorian i7-IV7 (https://ethanhein.com/wp/2021/oye-como-va/).
    chords = _section("Am7 D7 Am7 D7 Am7 D7 Am7 D7", "A", "natural_minor")
    d7 = _chord(chords, "D7")
    assert d7.secondary_dominant is None
    assert d7.roman_numeral == "IV7"
    assert any("Dorian" in i.detail for i in d7.interpretations)
    # Summertime (E minor): A7 -> B7 is IV7 -> V7, not a dodged V7/bVII.
    chords = _section("Em Am Em G A7 B7 Em", "E", "natural_minor")
    a7 = _chord(chords, "A7")
    assert a7.secondary_dominant is None and a7.deceptive_resolution is None
    # It is still V7/bVII when it goes there: D7 -> G in A minor.
    chords = _section("Am D7 G C Am", "A", "natural_minor")
    assert _chord(chords, "D7").secondary_dominant is not None


def test_no_secondary_dominant_of_a_diminished_degree():
    # Light My Fire intro in A: G D F Bb Eb Ab A. Eb -> Ab is not "V/vii"
    # (https://en.wikipedia.org/wiki/Secondary_chord).
    chords = _section("G D F Bb Eb Ab A", "A", "major")
    assert _chord(chords, "Eb").secondary_dominant is None
    # V/ii in minor (ii is diminished) is not used either: F#7 -> Bdim in A minor.
    chords = _section("Am F#7 Bdim E7 Am", "A", "natural_minor")
    assert _chord(chords, "F#7").secondary_dominant is None


def test_dorian_four_triad_going_to_seven_is_not_v_of_seven():
    # Riders on the Storm (E Dorian): Em A Em A D C Em.
    chords = _section("Em A Em A Am C D Em A Em A D C Em", "E", "natural_minor")
    assert all(c.secondary_dominant is None for c in chords if c.chord.symbol == "A")


def test_two_chord_verse_takes_the_key_of_the_chorus_after_it():
    # My Girl (UG): verses C F (I-IV in C), then the song moves up to D:
    # the last verse D G is I-IV in D, like the D major chorus after it.
    song = SongInput(title="t", artist="a", key="", key_mode="", sections=[
        SectionInput(name="Verse 1", chords=[ChordInput(symbol=c) for c in "C F C F C F C F".split()]),
        SectionInput(name="Chorus", chords=[ChordInput(symbol=c) for c in "C Dm7 F G C Dm7 F G C Dm7 G F G".split()]),
        SectionInput(name="Verse 3", chords=[ChordInput(symbol=c) for c in "D G D G D G D G".split()]),
        SectionInput(name="Chorus", chords=[ChordInput(symbol=c) for c in "D Em G A D Em G A Dmaj7 Em A G F#m Em Dmaj7".split()]),
    ])
    sections = analyze_song(song).sections
    assert sections[2].key.root_name == "D" and sections[2].key.mode == "major"
    assert [c.roman_numeral for c in sections[2].chords[:2]] == ["I", "IV"]
    assert sections[3].key_change is None


def test_related_two_of_a_secondary_dominant():
    # Misty (Eb): Bbm7 Eb7 Abmaj7 is ii7/IV V7/IV IV.
    chords = _section("Ebmaj7 Bbm7 Eb7 Abmaj7 Abm7 Db7 Ebmaj7", "Eb", "major")
    bbm7 = _chord(chords, "Bbm7")
    assert bbm7.interpretations[0].type == "related_ii"
    assert bbm7.interpretations[0].detail.startswith("ii7/IV")
    # Just the Way You Are (D): Am7 D7 Gmaj7.
    chords = _section("D Bm6 Gmaj7 Gm7 D/F# Am7 D7 Gmaj7 Gm7 D/F#", "D", "major")
    assert _chord(chords, "Am7").interpretations[0].detail.startswith("ii7/IV")


def test_parallel_minor_bridge_is_mixture_not_a_key_change():
    # Every Breath You Take (UG, G shapes): bridge Eb F Eb F Eb G is bVI-bVII-I.
    song = SongInput(title="t", artist="a", key="", key_mode="", sections=[
        SectionInput(name="Verse", chords=[ChordInput(symbol=c) for c in "G Em C D G G Em C D G".split()]),
        SectionInput(name="Chorus", chords=[ChordInput(symbol=c) for c in "C G A7 D G Em C D G".split()]),
        SectionInput(name="Bridge", chords=[ChordInput(symbol=c) for c in "Eb F Eb F Eb G".split()]),
    ])
    bridge = analyze_song(song).sections[2]
    assert bridge.key.root_name == "G" and bridge.key_change is None
    assert [c.roman_numeral for c in bridge.chords[:2]] == ["bVI", "bVII"]


def test_secondary_dominant_of_the_major_dominant_in_minor():
    # Shir LaShalom (A minor): Dm B7 E7 Am. E7 reads V7, so B7 is V7/V.
    chords = _section("Am Dm G7 C F Dm B7 E7 Am", "A", "natural_minor")
    assert _chord(chords, "B7").secondary_dominant == "V7/V"
    assert _chord(chords, "E7").roman_numeral == "V7"
    # To a minor v it stays V/v.
    chords = _section("Am B Em Am", "A", "natural_minor")
    assert _chord(chords, "B").secondary_dominant == "V/v"


def test_minor_key_with_major_dominant_is_found():
    # Agada Yapanit (UG, G minor): a short section Ab Fm Ab Fm G Cm is
    # VI iv VI iv V i in C minor; its V (G major) now counts for C minor.
    song = SongInput(title="t", artist="a", key="", key_mode="", sections=[
        SectionInput(name="Verse", chords=[ChordInput(symbol=c) for c in "Gm Cm D7 Gm Cm D7 Gm Am7b5 D Gm".split()]),
        SectionInput(name="Bridge", chords=[ChordInput(symbol=c) for c in "Ab Fm Ab Fm G Cm".split()]),
    ])
    bridge = analyze_song(song).sections[1]
    assert (bridge.key.root_name, bridge.key.mode) == ("C", "natural_minor")


def test_parallel_minor_arrival_is_not_a_key_area():
    # Michelle (UG, E shapes) still showed 13 key areas after the first fix,
    # flipping between E major and E minor: B7 -> Em is the parallel minor,
    # mixture on the same tonic (https://en.wikipedia.org/wiki/Parallel_key).
    chords = _section("E Am C D C B7 C B7 E Am C D C B7 C B7 Em E7 Am G C B7 Em E7 Am G C B7 E", "E", "major")
    song = SongInput(title="t", artist="a", key="E", key_mode="major", sections=[
        SectionInput(name="A", chords=[ChordInput(symbol=c.chord.symbol) for c in chords]),
    ])
    assert analyze_song(song).sections[0].key_areas == []


def test_michelle_passing_tonicizations_are_not_key_areas():
    """G7 → C then B7 Am Em, and E7 → Am then D: brief tonicizations in E."""
    from caspian.analysis.key_areas import find_key_areas
    from caspian.models.key import Key
    from caspian.parsing.chord_parser import parse_chord

    s = ("E Am C D C B7 C B7 Em G G7 C B7 Am Em Em B7 Em E C B7 E "
         "E7 Am D E Am C D C B7 Em G G7 C B7 Am Em Em B7 Em E C B7 E").split()
    chords = [parse_chord(x) for x in s]
    assert find_key_areas(chords, Key.from_name("E", "major")) == []


def test_stated_relative_minor_yields_when_song_rests_on_major():
    """UG states Em for Wish You Were Here; every section and the song end on G.

    Hooktheory puts the verse in G major:
    https://www.hooktheory.com/theorytab/view/pink-floyd/wish-you-were-here
    """
    from caspian.analysis.key_detector import stated_key_is_plausible
    from caspian.parsing.chord_parser import parse_chord

    intro = ["Em7", "G", "Em7", "A7sus4", "G"]
    verse = ["C", "D/F#", "Am/E", "G", "D/F#", "C", "Am", "G"]
    sections = [intro, verse, verse, intro, verse, intro]
    chords = [parse_chord(c) for s in sections for c in s]
    ends = [parse_chord(s[-1]) for s in sections]
    assert not stated_key_is_plausible(chords, "Em", ends)
    assert stated_key_is_plausible(chords, "G", ends)
    # Without section ends the old check keeps the stated key.
    assert stated_key_is_plausible(chords, "Em")

    # A minor song that rests on its minor tonic keeps the stated minor key.
    minor = [["Am", "F", "C", "G", "Am"], ["F", "G", "C", "E7", "Am"]]
    chords = [parse_chord(c) for s in minor for c in s]
    ends = [parse_chord(s[-1]) for s in minor]
    assert stated_key_is_plausible(chords, "Am", ends)


def test_power_chord_riff_with_one_major_triad_reads_minor():
    """Iron Man (UG): one "E" then B5 D5 E5 G5 riffs; 93% of chords fit E minor.

    Hooktheory: E Dorian / B minor
    (https://www.hooktheory.com/theorytab/view/black-sabbath/iron-man).
    """
    from caspian.analysis.key_detector import _auto_detect_key
    from caspian.parsing.chord_parser import parse_chord

    riff = "B5 D5 E5 G5 D5 E5".split()
    bridge = "B5 D5 B5 A#5 A5 E5 A5 A#5 B5 D5 B5 A#5 A5".split()
    chorus = "E5 D5 B5 E5 D5 B5".split()
    song = ["E"] + riff * 8 + bridge * 2 + chorus * 2 + riff * 2
    key = _auto_detect_key([parse_chord(c) for c in song])
    assert (key.root_name, key.mode) == ("E", "natural_minor")


def test_repeated_section_keeps_its_key():
    """Fade to Black's "Am C G Em" pre-verse read A minor, then C major after an instrumental."""
    from caspian.analysis.analyzer import analyze_song
    from caspian.models.input import SongInput

    pre = "Am C G Em " * 4
    secs = [
        ("Pre-verse", pre),
        ("Verse", "Am C G Em " * 3 + "Am C G E A C A D5 E5"),
        ("Instrumental", "C5 A C G#5 F#5 E A C A D5 E5 C5 A C G#5 F#5 E"),
        ("Pre-verse", pre),
    ]
    song = SongInput(title="t", key="D", sections=[
        {"name": n, "chords": [{"symbol": c} for c in cs.split()]} for n, cs in secs])
    a = analyze_song(song)
    first, again = a.sections[0].key, a.sections[3].key
    assert (again.root_name, again.mode) == (first.root_name, first.mode) == ("A", "natural_minor")


def test_section_moved_up_takes_the_earlier_key_moved_up():
    """שבט אחים ואחיות: verse Am Dm C F (A minor) returns as A#m D#m C# F#.

    The block read F# major (iii vi V I); it is i iv III VI a half step up.
    """
    from caspian.analysis.analyzer import analyze_song
    from caspian.models.input import SongInput

    secs = [("v", "Am Dm C F"), ("v", "Am Dm C F"),
            ("b", "F Dm Dm C Am/C B Esus4 F"),
            ("v2", "A#m D#m C# F#"), ("v2", "A#m D#m C# F#")]
    song = SongInput(title="t", key="Am", sections=[
        {"name": n, "chords": [{"symbol": c} for c in cs.split()]} for n, cs in secs])
    a = analyze_song(song)
    k = a.sections[3].key
    assert (k.root % 12, k.mode) == (10, "natural_minor")
    assert [c.roman_numeral for c in a.sections[3].chords] == ["i", "iv", "III", "VI"]


def test_stated_key_over_power_chord_tonic_yields_to_scale_fit():
    """UG states "E" for Iron Man, whose tonic is always E5; the chords fit E minor."""
    from caspian.analysis.key_detector import stated_key_is_plausible
    from caspian.parsing.chord_parser import parse_chord

    riff = "B5 D5 E5 G5 D5 E5".split()
    song = [parse_chord(c) for c in ["E"] + riff * 8]
    assert not stated_key_is_plausible(song, "E")
    assert stated_key_is_plausible(song, "Em")
    # A tonic that shows its third keeps the stated mode (Michelle in E, borrowed chords).
    michelle = [parse_chord(c) for c in "E Am C D C B7 E Am C D C B7 E Em G B7 E".split()]
    assert stated_key_is_plausible(michelle, "E")


def _parsed_sections(progs):
    from caspian.parsing.chord_parser import parse_chord
    return [[parse_chord(c) for c in p.split()] for p in progs]


def test_stated_key_most_sections_disagree_with_is_dropped():
    # UG states D for Fade to Black; its pre-verses and verses are Am C G Em,
    # and only the outro sits on D5 E5 G5 F#5.
    from caspian.analysis.key_detector import stated_key_is_plausible
    secs = _parsed_sections([
        "Am C G Em " * 4,
        "Am C G Em " * 3 + "Am C G E A C A D5 E5",
        "C5 A C G#5 F#5 E A C A D5 E5 C5 A C G#5 F#5 E",
        "Am C G Em " * 4,
        "Am C G Em " * 3 + "Am C G E A C",
        "A D5 E5 C5 A C G#5 F#5 E " * 2,
        "D5 E5 D5 E5 G5 F#5 D5 " * 2,
    ])
    chords = [c for s in secs for c in s]
    ends = [s[-1] for s in secs]
    assert stated_key_is_plausible(chords, "D", ends)
    assert not stated_key_is_plausible(chords, "D", ends, secs)


def test_modal_song_whose_sections_start_on_stated_tonic_keeps_it():
    # Sweet Home Alabama: D C G in every section reads G major on its own,
    # but each section starts on D, so UG's D (Mixolydian) stays.
    from caspian.analysis.key_detector import stated_key_is_plausible
    secs = _parsed_sections(["D C G " * 4, "D C G " * 4 + "F C", "D C G " * 3])
    chords = [c for s in secs for c in s]
    assert stated_key_is_plausible(chords, "D", [s[-1] for s in secs], secs)


def test_auto_key_follows_sections_that_rest_in_another_key():
    # Livin' on a Prayer (Tab4u, no stated key): the C chords, a final chorus
    # moved up to G minor (its F chords fit C) and a sheet ending on C made
    # the whole-sheet count lean to C major. Its sections open and come to
    # rest on Em; Hooktheory has the song in E minor, the outro in G minor.
    verse = "Em Em Em C D Em Em Em Em C D Em"
    chorus = "Em C D G C D Em C D Em C D Em"
    up = "Gm Eb F Bb Eb F Gm Eb F F Bb Eb F"
    song = SongInput(title="t", artist="a", sections=[
        SectionInput(name=n, chords=[ChordInput(symbol=c) for c in prog.split()])
        for n, prog in [
            ("Intro", "C D Em C D Em C"), ("Verse", verse), ("Pre", "C D D Em C D D Em C D D C D"),
            ("Chorus", chorus), ("Verse", verse), ("Chorus", chorus),
            ("Bridge", "Em C C C"), ("Chorus", up), ("Chorus", up), ("Ending", "Em C"),
        ]
    ])
    key = analyze_song(song).key
    assert (key.root_name, key.mode) == ("E", "natural_minor")


def _song_key(progs, key=""):
    song = SongInput(title="t", artist="a", key=key, sections=[
        SectionInput(name=f"P{i}", chords=[ChordInput(symbol=c) for c in p.split()])
        for i, p in enumerate(progs)
    ])
    k = analyze_song(song).key
    return k.root_name, k.mode


def test_song_dwelling_on_iv_reads_the_key_a_fifth_up():
    # Time After Time (Tab4u): verse F C F C ... F G Em F; Em fits neither F
    # major nor F minor. Hooktheory has the song in C major.
    verse = "F C " * 8 + "F G Em F F G Em F"
    chorus = "G Am F G C G Am F G C"
    assert _song_key(["F G Em F", verse, verse, chorus, "F G Em F", verse, chorus, "F F F F"]) == ("C", "major")


def test_blues_whose_lines_end_on_iv7_reads_the_i_key():
    # Sweet Home Chicago (UG): a 12-bar blues in E, B7 -> A7 is V7 -> IV7.
    verse = "E5 A5 E5 A7 E5 B7 A7"
    assert _song_key(["A Am E7 B7", verse, verse, "E5 A5 E5 B7 A7 E5", verse, "E5 A5 E5 B7 A7"]) == ("E", "major")


def test_song_with_v_of_v_keeps_its_key():
    # A plain I IV V song with a V/V (D in G) stays in G.
    assert _song_key(["G C G D", "G Em C D", "A D G G", "G C D G"]) == ("G", "major")


def test_minor_rock_chorus_moved_up_reads_minor_not_its_vii():
    # Livin' on a Prayer's last choruses: Gm Eb F Bb ... dwell on F (VII) but
    # Eb has no place in F major; Hooktheory has the outro in G minor.
    verse = "Em Em Em C D Em Em Em Em C D Em"
    up = "Gm Eb F Bb Eb F Gm Eb F F Bb Eb F"
    song = SongInput(title="t", artist="a", key="Em", sections=[
        SectionInput(name=f"P{i}", chords=[ChordInput(symbol=c) for c in p.split()])
        for i, p in enumerate([verse, verse, up])
    ])
    last = analyze_song(song).sections[-1].key
    assert (last.root_name, last.mode) == ("G", "natural_minor")


def test_mixolydian_sections_stay_in_the_home_key():
    # Sweet Home Alabama: D C G sections that open on D stay in D (Mixolydian),
    # and Em-D sections that open on Em stay in E minor (Dorian).
    assert all(s.key.root_name == "D" for s in analyze_song(SongInput(title="t", artist="a", key="D", sections=[
        SectionInput(name=f"P{i}", chords=[ChordInput(symbol=c) for c in ("D C G " * 4).split()])
        for i in range(3)
    ])).sections)


def test_last_chorus_up_a_minor_third_keeps_the_minor_mode():
    # UG's Livin' on a Prayer: last chorus Bb Eb Fsus4 F ... Gm in an E minor
    # song. Same notes as Bb major, but the song moves up to G minor
    # (Hooktheory), not a tritone away to Bb major.
    song = SongInput(title="t", artist="a", sections=[
        SectionInput(name=n, chords=[ChordInput(symbol=c) for c in p.split()])
        for n, p in [
            ("Verse", "Em C D Em Em C D Em"),
            ("Chorus", "Em C D G C D7sus4 Em C D G C D7sus4 Em"),
            ("Verse", "Em C D Em Em C D Em"),
            ("Chorus", "Bb Eb Fsus4 F Bb Eb F7sus4 Gm Eb F Bb Eb F7sus4 Bb Eb Fsus4 F Bb Eb F7sus4 Gm Eb F Bb Eb F7sus4"),
        ]
    ])
    last = analyze_song(song).sections[-1].key
    assert (last.root_name, last.mode) == ("G", "natural_minor")
