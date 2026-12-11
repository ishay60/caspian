from caspian.theory.chord_naming import name_chord

C3, E3, G3, C4, E4 = 48, 52, 55, 60, 64


def test_triads_and_inversions():
    assert name_chord([C3, G3, C4, E4]) == "C"
    assert name_chord([E3, G3, C4]) == "C/E"
    assert name_chord([57, 60, 64]) == "Am"


def test_sevenths_and_no_fifth_voicings():
    assert name_chord([47, 51, 54, 58]) == "Bmaj7"
    assert name_chord([47, 51, 57]) == "B7"         # B D# A, no fifth
    assert name_chord([50, 54, 57, 60]) == "D7"
    assert name_chord([57, 60, 64, 67]) == "Am7"


def test_flats_and_too_few_notes():
    assert name_chord([51, 55, 58, 62], prefer_flats=True) == "Ebmaj7"
    assert name_chord([51, 55, 58, 62]) == "Ebmaj7"   # no key: major chords on black keys take flats
    assert name_chord([49, 52, 56, 59]) == "C#m7"
    assert name_chord([48, 55]) is None             # a power chord: no third
    assert name_chord([]) is None
