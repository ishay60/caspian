from caspian.analysis.tab_key import estimate_key

A_MINOR_RIFF = [57, 60, 64, 69, 67, 64, 62, 60, 59, 57, 64, 57, 60, 57]   # A C E A G E D C B A E A C A
C_MAJOR_RIFF = [48, 52, 55, 60, 59, 55, 53, 52, 50, 48, 55, 48, 52, 48]   # C E G C B G F E D C G C E C


def test_a_minor_riff_is_a_minor_not_its_relative_major():
    assert estimate_key(A_MINOR_RIFF) == "Am"


def test_c_major_riff_is_c():
    assert estimate_key(C_MAJOR_RIFF) == "C"


def test_too_few_notes_says_nothing():
    assert estimate_key([60, 64, 67]) is None
