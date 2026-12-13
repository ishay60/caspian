"""Line-cliché notes spelled the way their chords spell them (live, 13 Dec 2026)."""
from caspian.api import _line_notes
from caspian.theory.pitch import note_name_in_chord


def test_seventh_of_c7_is_b_flat():
    assert note_name_in_chord(10, "C") == "Bb"
    assert note_name_in_chord(11, "C") == "B"


def test_slash_bass_as_written():
    assert note_name_in_chord(8, "A", "G#") == "G#"
    assert note_name_in_chord(6, "A", "F#") == "F#"


def test_augmented_fifth_is_sharp():
    assert note_name_in_chord(8, "C", augmented=True) == "G#"
    assert note_name_in_chord(8, "C") == "Ab"


def test_line_over_c_cmaj7_c7():
    assert _line_notes([0, 11, 10], ["C", "Cmaj7", "C7"], str) == ["C", "B", "Bb"]


def test_rising_line_bb_b_c():
    # Something's bridge-to-verse line: C7 has Bb, then B, then C.
    assert _line_notes([10, 11, 0], ["C7", "Cmaj7", "C"], str) == ["Bb", "B", "C"]
