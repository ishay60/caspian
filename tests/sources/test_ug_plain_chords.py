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


PARTLY_TAGGED = """[ch]D7M/F#[/ch]                  E7/9
words of the first line here
Em7/9              Fo       [ch]F#m7/5b[/ch]   [ch]F#m6[/ch]
words of the second line here
B7/9       Em7/9 F#7/5+  Bm7/9   G#m7/5b
words of the third line here
  [ch]Em7[/ch]              [ch]Cm6[/ch]    [ch]Bm6[/ch]  G/A A7/9b  [ch]D6/9[/ch]
words of the fourth line here
"""


def test_chord_names_ugs_tagger_missed_are_read():
    """Desafinado (UG 33755): UG tags only some cifras on a line, and misses whole lines."""
    rows = [ln for s in parse_ug_content(_mark_plain_chords(PARTLY_TAGGED)) for ln in s.lines]
    chords = [r.split() for r in rows if not r.startswith("words")]
    assert chords == [
        ["D7M/F#", "E7/9"],
        ["Em7/9", "Fo", "F#m7/5b", "F#m6"],
        ["B7/9", "Em7/9", "F#7/5+", "Bm7/9", "G#m7/5b"],
        ["Em7", "Cm6", "Bm6", "G/A", "A7/9b", "D6/9"],
    ]
