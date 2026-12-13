"""Songs whose tab (or best-known version) is filed under a longer title.

Rows are Ultimate Guitar search results as listed on 13 Dec 2026
(kind, title, artist, rating, votes, part), trimmed to the ones that matter.
"""
from caspian.sources.base import SearchResult, match_score, rank_results


def _rows(rows):
    return [SearchResult(source="ultimate_guitar", title=t, artist=a, url=f"https://x/{i}",
                         rating=rt, rating_count=v, kind="chords" if k == "C" else "tab",
                         part=p if k == "T" else "")
            for i, (k, t, a, rt, v, p) in enumerate(rows)]


VOODOO = _rows([
    ("C", "Barracuda", "Voodoo Child", 0, 0, ""),
    ("C", "Voodoo Child", "\"Sir\" Oliver Mally's Blues Distillery", 4.772, 4, ""),
    ("C", "Voodoo Child Slight Return", "Jimi Hendrix", 4.80251, 157, ""),
    ("T", "Voodoo Child", "John Mayer", 4.3005, 5, "solo"),
    ("T", "Voodoo Child", "Porch", 0, 0, ""),
    ("T", "Voodoo Child", "Rogue Traders", 3.72338, 10, ""),
    ("T", "Voodoo Child Slight Return", "Jimi Hendrix", 4.55412, 263, ""),
    ("T", "Voodoo Child Slight Return", "Jimi Hendrix", 4.69482, 769, ""),
    ("T", "Voodoo Chile", "Jimi Hendrix", 4.85178, 28, ""),
])

BRICK = _rows([
    ("C", "Another Brick In The Wall", "Pink Floyd", 4.80447, 619, ""),
    ("C", "Another Brick In The Wall", "Jeremy Johnson", 0, 0, ""),
    ("C", "Another Brick In The Wall Part 2", "Pink Floyd", 4.81392, 2720, ""),
    ("C", "Another Brick In The Wall Part 1", "Pink Floyd", 4.69321, 188, ""),
    ("T", "Another Brick In The Wall", "Korn", 4.65024, 13, ""),
    ("T", "Another Brick In The Wall", "Skywind", 3.05771, 4, ""),
    ("T", "Another Brick In The Wall Part 2", "Pink Floyd", 4.60623, 222, "solo"),
    ("T", "Another Brick In The Wall Part 2", "Pink Floyd", 4.2953, 144, ""),
])

SHINE = _rows([
    ("C", "Shine On You Crazy Diamond", "Pink Floyd", 4.86672, 354, ""),
    ("C", "Shine On You Crazy Diamond", "Christy Moore", 4.78843, 66, ""),
    ("C", "Shine On You Crazy Diamond Part Iv", "Pink Floyd", 4.7839, 592, ""),
    ("T", "Shine On You Crazy Diamond", "David Gilmour", 4.82262, 130, ""),
    ("T", "Shine On You Crazy Diamond Part I - V", "Pink Floyd", 4.87823, 659, ""),
    ("T", "Shine On You Crazy Diamond Part Ii", "Pink Floyd", 4.8936, 12, "solo"),
    ("T", "Crazy On You", "Heart", 4.84716, 655, "intro"),
])


def test_title_plus_short_subtitle_counts_as_the_title():
    hendrix = VOODOO[2]
    assert match_score("voodoo child", hendrix) == 2
    # A one-word query is too loose for this ("Love" is not "Love Story").
    assert match_score("love", SearchResult(source="s", title="Love Story", artist="x", url="u")) == 1
    # A long tail is another song.
    long_tail = SearchResult(source="s", title="Free Bird The Devil Named Music", artist="x", url="u")
    assert match_score("free bird", long_tail) == 1


def test_voodoo_child_finds_hendrix_first_with_his_tabs():
    top = rank_results("voodoo child tab", VOODOO, limit=5)
    assert (top[0].artist, top[0].kind) == ("Jimi Hendrix", "chords")
    assert len(top[0].tabs) == 2


def test_another_brick_pink_floyd_comes_with_tabs():
    top = rank_results("another brick in the wall tab", BRICK, limit=5)
    assert top[0].artist == "Pink Floyd"
    assert top[0].tabs
    # The plain-title card also lists the Part 2 tabs, so it isn't tab-less.
    plain = next(x for x in top if x.artist == "Pink Floyd" and x.title == "Another Brick In The Wall")
    assert {t.title for t in plain.tabs} == {"Another Brick In The Wall Part 2"}


def test_shine_on_pink_floyd_card_lists_the_part_tabs():
    top = rank_results("shine on you crazy diamond tab", SHINE, limit=5)
    assert (top[0].artist, top[0].title) == ("Pink Floyd", "Shine On You Crazy Diamond")
    assert [t.title for t in top[0].tabs][0] == "Shine On You Crazy Diamond Part I - V"
    # Heart's "Crazy On You" is not pulled in.
    assert all(t.artist == "Pink Floyd" for t in top[0].tabs)


def test_a_card_with_its_own_tabs_keeps_only_them():
    rows = _rows([
        ("C", "Song Name", "A", 4.8, 100, ""),
        ("T", "Song Name", "A", 4.5, 50, ""),
        ("T", "Song Name Live", "A", 4.9, 500, ""),
    ])
    top = rank_results("song name", rows, limit=5)
    card = next(x for x in top if x.title == "Song Name")
    assert [t.title for t in card.tabs] == ["Song Name"]
