"""A sheet's capo, and the chord-equivalence tables UG sheets put under the song."""

from caspian.sources.capo import capo_from_text
from caspian.sources.ultimate_guitar import parse_ug_content

# The end of "Hey Jude" (UG ver 7, tabs.ultimate-guitar.com/tab/the-beatles/hey-jude-chords-1061739):
# the song is played with a capo on 3, and below it are the same chords for
# other capo positions. Those were read as 54 more chords of the outro.
HEY_JUDE_TAIL = """Hey Jude chords
The Beatles 1968 (Paul McCartney)

Capo III **

[Outro]
[tab][ch]D[/ch]        [ch]C[/ch]           [ch]G[/ch]                [ch]D[/ch]
Na na na na na na na na na na na, hey Jude[/tab]

** Alternates:

Capo I

[ch]D[/ch]     = [ch]E[/ch]
[ch]A[/ch]     = [ch]B[/ch]
[ch]Asus4[/ch] = [ch]Bsus[/ch]

Open

[ch]D[/ch]     = [ch]F[/ch]
[ch]Bm[/ch]    = [ch]Dm[/ch]
[ch]C[/ch]     = [ch]Eb[/ch]
"""


def test_equivalence_table_is_not_part_of_the_song():
    sections = parse_ug_content(HEY_JUDE_TAIL)
    text = "\n".join(line for s in sections for line in s.lines)
    assert "Eb" not in text and "Bsus" not in text and "Dm" not in text
    assert "Na na na" in text


def test_capo_in_roman_numerals():
    assert capo_from_text(HEY_JUDE_TAIL) == 3


def test_capo_forms():
    assert capo_from_text("Capo 2") == 2
    assert capo_from_text("CAPO: 4th fret") == 4
    assert capo_from_text("capo on 1st fret\n[Verse]") == 1
    assert capo_from_text("No capo\n[Verse]") == 0
    assert capo_from_text("[Verse]\nG C D") == 0


def test_capo_listed_far_below_is_an_alternative():
    text = "\n".join(["[Verse]", "G C D"] * 10 + ["Capo V", "D = C"])
    assert capo_from_text(text) == 0
