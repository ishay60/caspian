from caspian.sources.base import SearchResult, rank_results


def r(source, title, artist, rating=0.0, votes=0):
    return SearchResult(source=source, title=title, artist=artist, url=f"https://x/{source}/{title}/{rating}", rating=rating, rating_count=votes)


def test_exact_title_beats_highly_rated_loose_match():
    # Live bug: UG's loose matches (rated) hid the exact Tab4u song (unrated).
    results = [
        r("ultimate_guitar", "ערב של יום בהיר", "אפרים ואסתר שמיר", 4.9, 300),
        r("ultimate_guitar", "איזה יום", "דודו טסה", 4.8, 200),
        r("tab4u", "יום שישי חזר", "מתי כספי"),
    ]
    top = rank_results("יום שישי חזר", results, limit=4)
    assert (top[0].source, top[0].title) == ("tab4u", "יום שישי חזר")


def test_one_best_version_per_song_per_source():
    results = [r("ultimate_guitar", "Let It Be", "The Beatles", 4.0 + i / 10, 100) for i in range(4)]
    results.append(r("tab4u", "Let It Be", "The Beatles"))
    top = rank_results("let it be", results, limit=4)
    assert [(x.source, x.rating) for x in top] == [("ultimate_guitar", 4.3), ("tab4u", 0.0)]


def test_artist_words_count_as_a_match():
    results = [r("ultimate_guitar", "Random", "Someone", 5.0, 500), r("tab4u", "יום שישי חזר", "מתי כספי")]
    assert rank_results("מתי כספי", results, limit=2)[0].artist == "מתי כספי"


def test_exact_title_first_with_ug_fuzzy_results():
    # What UG returned to the Fly server for "i me mine" (2026-12-02): loose
    # matches mixed in, the real song rated lower. The user couldn't find it.
    results = [
        r("ultimate_guitar", "He Was A Friend Of Mine", "Dave Van Ronk", 4.9, 400),
        r("ultimate_guitar", "End Of The Road", "Boyz II Men", 4.8, 236),
        r("ultimate_guitar", "I Me Mine", "The Beatles", 4.2, 12),
        r("ultimate_guitar", "I Me Mine", "The Beatles", 4.0, 3),
    ]
    top = rank_results("i me mine", results, limit=10)
    assert [(x.artist, x.title) for x in top[:1]] == [("The Beatles", "I Me Mine")]
    assert sum(x.title == "I Me Mine" for x in top) == 1  # one best version
