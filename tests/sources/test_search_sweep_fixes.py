"""Search misses found by the live 95-song sweep (13 Dec 2026, caspian.fly.dev)."""

from caspian.sources.base import SearchResult, match_score, rank_results


def _r(title, artist, source="ultimate_guitar", kind="chords", url=None, rating=4.5, votes=100):
    return SearchResult(source=source, title=title, artist=artist, kind=kind, rating=rating,
                        rating_count=votes, url=url or f"https://x/{source}/{title}-{artist}-{kind}")


def test_an_artist_typed_without_its_accent_still_matches():
    # "Love on Top Beyonce" listed Elvis first: UG spells the artist "Beyoncé".
    assert match_score("Love on Top Beyonce", _r("Love On Top", "Beyoncé")) == 1
    assert match_score("Manha de Carnaval Luiz Bonfa", _r("Manhã De Carnaval", "Luiz Bonfá")) == 1


def test_the_song_typed_with_its_artist_comes_before_well_rated_loose_matches():
    results = [
        _r("Cant Help Falling In Love", "Elvis Presley", votes=9000),
        _r("Love On The Brain", "Rihanna", votes=5000),
        _r("Love On Top", "Beyoncé", kind="tab", votes=20),
    ]
    assert rank_results("Love on Top Beyonce", results, 10)[0].title == "Love On Top"


def test_a_chord_sheet_comes_before_another_sites_tab_only_page():
    # יש לי סיכוי: UG has only a tab page, Tab4u has the chords; both name the title.
    results = [
        _r("יש לי סיכוי", "Eviatar Banai", kind="tab", votes=300),
        _r("יש לי סיכוי", "אביתר בנאי", source="tab4u", votes=0, rating=0),
    ]
    top = rank_results("יש לי סיכוי", results, 10)
    assert [(r.source, r.kind) for r in top] == [("tab4u", "chords"), ("ultimate_guitar", "tab")]


def test_asking_for_a_tab_still_puts_the_tab_first():
    results = [
        _r("Slow Tide", "Band", kind="tab", votes=300),
        _r("Slow Tide", "Other Band", source="tab4u", votes=0, rating=0),
    ]
    assert rank_results("slow tide tab", results, 10)[0].kind == "tab"


# --- 60-query search sweep (13 Dec 2026, caspian.fly.dev) ---

def test_a_typo_in_a_long_word_still_matches():
    assert match_score("yesturday beatles", _r("Yesterday", "The Beatles")) == 1
    assert match_score("sweet home alabma", _r("Sweet Home Alabama", "Lynyrd Skynyrd")) == 2
    # Short words and Hebrew are compared as typed.
    assert match_score("love", _r("Live", "X")) == 0
    assert match_score("hello", _r("Hallo", "X")) == 2  # a typo away, but...
    top = rank_results("hello", [_r("Hallo", "X", votes=9000), _r("Hello", "Adele", votes=10)], 10)
    assert top[0].title == "Hello"  # ...the title spelled as typed comes first


def test_typo_query_lists_the_song_first():
    results = [
        _r("Let It Be", "The Beatles", source="tab4u", votes=900),
        _r("Hey Jude", "The Beatles", source="tab4u", votes=800),
        _r("Yesterday", "The Beatles", votes=50),
    ]
    assert rank_results("yesturday beatles", results, 10)[0].title == "Yesterday"
    results = [
        _r("Sweet Home Alabma", "Lynyrd Skynyrd", kind="tab", votes=10),
        _r("Sweet Home Alabama", "Lynyrd Skynyrd", votes=5000),
    ]
    top = rank_results("sweet home alabma", results, 10)[0]
    assert (top.title, top.kind) == ("Sweet Home Alabama", "chords")


def test_a_mashup_is_not_the_song_with_a_subtitle():
    results = [
        _r("Coldplay - Yellow - Fix You", "Misc Mashups", votes=900),
        _r("Coldplay - Yellow - The Cranberries - Linger", "Misc Mashups", votes=800),
        _r("Yellow", "Coldplay", votes=100),
    ]
    top = rank_results("Coldplay Yellow", results, 10)[0]
    assert (top.title, top.artist) == ("Yellow", "Coldplay")
    # The subtitle rule still holds for real subtitles.
    assert match_score("voodoo child", _r("Voodoo Child Slight Return", "Jimi Hendrix")) == 2
