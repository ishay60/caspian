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
    # The other versions stay reachable under the best one, best first.
    assert [v.rating for v in top[0].versions] == [4.2, 4.1, 4.0]
    assert top[1].versions == []


def test_many_votes_beat_a_slightly_higher_rating():
    # UG's David Bowie "Life On Mars" chords as listed on 2026-12-03:
    # (version, rating, votes). Ver 7 (1,484 votes) used to lose to ver 10
    # (250 votes) because the score stopped counting votes past 100.
    listed = [(1, 4.68836, 1032), (2, 4.43929, 48), (3, 4.73702, 254), (4, 4.46692, 15),
              (5, 4.60009, 46), (6, 4.57674, 100), (7, 4.84624, 1484), (8, 4.85347, 42),
              (9, 4.73354, 18), (10, 4.90673, 250), (11, 4.84732, 14), (12, 4.78368, 9)]
    results = [r("ultimate_guitar", "Life On Mars", "David Bowie", rating, votes).model_copy(update={"version": v})
               for v, rating, votes in listed]
    top = rank_results("life on mars", results, limit=10)
    assert len(top) == 1
    assert top[0].version == 7
    assert [v.version for v in top[0].versions][:2] == [1, 10]
    assert len(top[0].versions) == 11


def test_few_votes_do_not_beat_many():
    few = r("ultimate_guitar", "Song", "A", 5.0, 3)
    many = r("ultimate_guitar", "Song", "A", 4.6, 800)
    assert many.quality_score() > few.quality_score()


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


def test_a_words_only_page_goes_after_equal_matches_that_have_chords():
    """Tab4u marks a song with only its words "ללא אקורדים"; it stays in the
    list, after the songs that match as well and have chords."""
    words = SearchResult(source="tab4u", title="שיר א", artist="להקה", url="u1", kind="lyrics")
    chords = SearchResult(source="tab4u", title="שיר ב", artist="להקה", url="u2")
    assert [r.url for r in rank_results("להקה", [words, chords], limit=5)] == ["u2", "u1"]
    # An exact title still comes first: the user asked for that song.
    assert rank_results("שיר א", [chords, words], limit=5)[0].url == "u1"
