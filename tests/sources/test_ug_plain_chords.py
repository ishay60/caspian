"""Old UG sheets tag only a chord legend; their chord rows are plain text."""

from caspian.sources.ultimate_guitar import _mark_plain_chords, parse_ug_content

OLD_PAGE = """[ch]Em7[/ch]   x7x787
[ch]Cm6[/ch]   x3121x
[ch]Bm6[/ch]   x2x434

Fmaj7    G7(b5)
Gm7       C7
Fmaj7                 G7(b5)
words of the first line here
Gm7            A7(b9)
words of the second line here
Dm7       E7
last words
"""


def test_bare_chord_rows_are_read_when_only_the_legend_is_tagged():
    sections = parse_ug_content(_mark_plain_chords(OLD_PAGE))
    rows = [ln for s in sections for ln in s.lines]
    assert rows[0].split() == ["Fmaj7", "G7(b5)"]
    assert "words of the first line here" in rows
    assert not any("Em7" in r for r in rows)  # the legend stays out


def test_tagged_page_is_left_alone():
    page = "[ch]C[/ch]      [ch]G[/ch]\nsome words here\n[ch]Am[/ch]   [ch]F[/ch]\nmore words here\nA B\n"
    assert _mark_plain_chords(page) == page
