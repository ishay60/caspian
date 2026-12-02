"""Live bug (2026-12-02): in D minor, Bb was shown as A# (and G minor's Eb as D#):
flat vs sharp was decided from the root letter alone, ignoring the mode."""

import pytest

from caspian.models.key import Key
from caspian.theory.pitch import note_name_in_key


@pytest.mark.parametrize("root,mode,expected", [
    ("D", "natural_minor", ["D", "E", "F", "G", "A", "Bb", "C"]),
    ("G", "natural_minor", ["G", "A", "Bb", "C", "D", "Eb", "F"]),
    ("C", "natural_minor", ["C", "D", "Eb", "F", "G", "Ab", "Bb"]),
    ("F", "natural_minor", ["F", "G", "Ab", "Bb", "C", "Db", "Eb"]),
    ("Bb", "natural_minor", ["Bb", "C", "Db", "Eb", "F", "Gb", "Ab"]),
    ("A", "natural_minor", ["A", "B", "C", "D", "E", "F", "G"]),
    ("E", "natural_minor", ["E", "F#", "G", "A", "B", "C", "D"]),
    ("F", "major", ["F", "G", "A", "Bb", "C", "D", "E"]),
    ("E", "major", ["E", "F#", "G#", "A", "B", "C#", "D#"]),
    ("D", "dorian", ["D", "E", "F", "G", "A", "B", "C"]),
])
def test_each_scale_degree_gets_its_own_letter(root, mode, expected):
    k = Key.from_name(root, mode)
    assert [note_name_in_key(p, k.scale_pitches, k.mode, key_root_name=k.root_name) for p in k.scale_pitches] == expected
