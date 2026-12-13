"""Base classes and models for chord sheet sources."""

from __future__ import annotations

import re
import unicodedata

from abc import ABC, abstractmethod

from pydantic import BaseModel, Field

from .transliterate import HEBREW, is_latin_query, sounds_like


class SearchResult(BaseModel):
    """A chord sheet search result from any source.

    Attributes:
        source: Source identifier (e.g., "ultimate_guitar", "tab4u")
        title: Song title
        artist: Artist/band name
        url: Direct URL to the chord sheet
        rating: Quality rating on 0-5 scale (0 if not available)
        rating_count: Number of ratings/votes (0 if not available)
        has_bars: Whether this source includes bar lines in notation
        version: The site's version number for this song (UG's "ver 7"), 0 if none
        versions: The other versions of the same song on the same source, best
            first, so the user can pick one the ranking didn't
        kind: "chords" for a chord sheet, "tab" for a tablature page (UG "Tab"),
            "lyrics" for a page with the words only (Tab4u "ללא אקורדים")
        part: For a tab, the part of the song it covers ("solo", "intro"), "" for all
        tabs: The song's tablature pages on the same source, best first
        gp_files: The song's Guitar Pro files on the same source (UG "Pro"),
            best first. Caspian doesn't download them: the user opens the page,
            downloads the file and opens it with "Open Guitar Pro file".
    """

    source: str
    title: str
    artist: str
    url: str
    rating: float = 0.0
    rating_count: int = 0
    has_bars: bool = False
    version: int = 0
    versions: list["SearchResult"] = Field(default_factory=list)
    kind: str = "chords"
    part: str = ""
    tabs: list["SearchResult"] = Field(default_factory=list)
    gp_files: list["SearchResult"] = Field(default_factory=list)
    match: int = 0  # set by rank_results: 2 the title, 1 every word, 0 a loose match

    def quality_score(self) -> float:
        """Calculate a quality score for this result.

        Returns:
            Score from 0-100 based on rating and vote count.
            Higher scores indicate better quality/confidence.
        """
        if self.rating == 0 and self.rating_count == 0:
            return 65.0

        # Bayesian average: the rating is pulled toward a modest prior until it
        # has enough votes behind it. The old formula stopped counting votes at
        # 100, so a 4.91 from 250 votes beat a 4.85 from 1,484 (Life On Mars).
        weighted = (self.rating * self.rating_count + _PRIOR_RATING * _PRIOR_VOTES) / (
            self.rating_count + _PRIOR_VOTES
        )
        return weighted / 5.0 * 100.0


_PRIOR_RATING = 3.5
_PRIOR_VOTES = 100


class RawSection(BaseModel):
    """A section in a raw chord sheet."""

    name: str
    lines: list[str] = Field(default_factory=list)
    # Tablature in the section, as written (staff lines; a blank line between staves).
    tabs: list[str] = Field(default_factory=list)
    # For each staff in tabs, how many of the section's lines come before it.
    tab_anchors: list[int] = Field(default_factory=list)


class RawChordSheet(BaseModel):
    """Raw chord sheet before conversion to SongInput."""

    title: str
    artist: str
    key: str | None = None
    # The fret the sheet puts the capo on; the chords are shapes, so the song
    # sounds this many half steps above them (0 when the sheet names none).
    capo: int = 0
    # The tuning the site states for the tab, open strings low to high
    # ("D A D G B E"), when it isn't standard; None for standard or unknown.
    tuning: list[str] | None = None
    sections: list[RawSection] = Field(default_factory=list)
    source_url: str
    raw_text: str | None = None

    def to_format_a(self) -> str:
        """Convert to Caspian's Format A input format."""
        lines = []

        lines.append(f"title: {self.title}")
        lines.append(f"artist: {self.artist}")

        if self.key:
            lines.append(f"key: {self.key}")

        lines.append("")

        for section in self.sections:
            lines.append(f"[{section.name}]")
            for line in section.lines:
                lines.append(line)
            lines.append("")

        return "\n".join(lines)


class ChordSheetSource(ABC):
    """Abstract base class for chord sheet sources."""

    @abstractmethod
    async def search(self, query: str, limit: int = 10) -> list[SearchResult]:
        """Search for chord sheets matching the query."""
        pass

    @abstractmethod
    async def fetch(self, url_or_id: str) -> RawChordSheet:
        """Fetch a specific chord sheet."""
        pass


def _words(text: str) -> list[str]:
    # An apostrophe is dropped, not split on: "can't" and UG's "Cant" are one word.
    text = re.sub(r"['\u2019\u05f3]", "", text)
    # Accents are dropped, so "beyonce" finds UG's "Beyoncé" and "manha" its "Manhã"
    # (live sweep 13 Dec 2026: "Love on Top Beyonce" listed an Elvis song first).
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return re.sub(r"[^\w\s]", " ", text).casefold().split()


# Words a user adds to say what they want, not part of the song's name.
_PART_WORDS = {"solo", "intro", "outro", "riff"}
_KIND_WORDS = {"tab", "tabs", "chords", "chord"}


def song_query(query: str) -> str:
    """The query without "tab", "solo" and the like ("free bird solo tab" -> "free bird").

    The sites search song titles, so those words would find nothing. A query
    made only of such words is left alone (it may be a song's name).
    """
    kept = [w for w in query.split() if w.casefold().strip(".,") not in _PART_WORDS | _KIND_WORDS]
    return " ".join(kept) if kept else query


_MAX_SUBTITLE_WORDS = 3


def title_guesses(query: str) -> list[str]:
    """The query with one or two words cut from the end or the start.

    "So What Miles Davis" -> "So What Miles", "So What", "What Miles Davis",
    "Miles Davis": one of them is the title when the artist was typed too.
    Only for queries of three words or more, and each guess keeps two words.
    """
    words = song_query(query).split()
    if len(words) < 3:
        return []
    guesses = [words[:-1], words[:-2], words[1:], words[2:]]
    return list(dict.fromkeys(" ".join(g) for g in guesses if len(g) >= 2))


def _typo(a: str, b: str) -> bool:
    """Whether two Latin words of five letters or more differ by one typo.

    One letter added, dropped, changed or two side by side swapped
    (Damerau-Levenshtein distance 1), first letter kept: "yesturday" is
    "yesterday", "alabma" is "alabama" (live sweep 13 Dec 2026: both missed).
    """
    if a == b or min(len(a), len(b)) < 5 or abs(len(a) - len(b)) > 1 or a[0] != b[0]:
        return False
    if not (a.isascii() and b.isascii()):
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        return len(diff) == 1 or (len(diff) == 2 and diff[1] == diff[0] + 1
                                  and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])
    short, long_ = sorted((a, b), key=len)
    return any(long_[:i] + long_[i + 1:] == short for i in range(len(long_)))


def _same_word(a: str, b: str) -> bool:
    return a == b or _typo(a, b)


def _same_words(a: list[str], b: list[str]) -> bool:
    return len(a) == len(b) and all(_same_word(x, y) for x, y in zip(a, b))


# UG files medleys and mashups under these artists, titled by the songs in them
# ("Coldplay - Yellow - Fix You"): such a title is not a song with a subtitle.
_MEDLEY_WORDS = {"mashup", "mashups", "medley", "medleys"}


def _subtitled(title: list[str], name: list[str]) -> bool:
    """Whether `title` is `name` followed by a subtitle of at most three words."""
    return (len(name) >= 2 and len(name) < len(title) <= len(name) + _MAX_SUBTITLE_WORDS
            and title[:len(name)] == name)


def match_score(query: str, r: "SearchResult", spellings: tuple[str, ...] = ()) -> int:
    """2: the title is the query; 1: every query word is in the title or artist; 0: neither.

    A title that is the query plus a short subtitle also counts as the title
    (UG lists Hendrix's song as "Voodoo Child Slight Return" and Pink Floyd's as
    "Another Brick In The Wall Part 2"), when the query has two words or more.
    A query in Latin letters is also compared by sound with Hebrew titles,
    so "ein li eretz acheret" finds אין לי ארץ אחרת.
    """
    q = _words(song_query(query))
    title = _words(r.title)
    artist = _words(r.artist)
    if _same_words(title, q):
        return 2
    # "Coldplay Yellow" is not UG's mashup "Coldplay - Yellow - Fix You" (live
    # sweep 13 Dec 2026: two mashups were listed above Coldplay's Yellow).
    if not _MEDLEY_WORDS & set(artist) and _subtitled(title, q):
        return 2
    words = title + artist
    plain = 1 if all(any(_same_word(w, x) for x in words) for w in q) else 0
    if not plain and 2 <= len(title) < len(q) and title in (q[:len(title)], q[-len(title):]):
        # The title typed with the wrong artist: "אגדת דשא שלמה ארצי" is Arik
        # Einstein's song on Tab4u, and was listed 29th behind Artzi's songs
        # (live sweep, 13 Dec 2026). The whole title, in order, beats loose matches.
        return 1
    if not plain and is_latin_query(query) and HEBREW.search(r.title + r.artist):
        return sounds_like(" ".join(q), r.title, r.artist)
    return plain


_MAX_GP_FILES = 3


def rank_results(
    query: str, results: list["SearchResult"], limit: int, spellings: tuple[str, ...] = ()
) -> list["SearchResult"]:
    """Order search results by how well they match the query, then by rating.

    Exact title match > every query word in title/artist > the rest, so a
    well-rated loose match can never push the song the user typed off the list.
    Keeps the best chord sheet of each song per source on the list, with the
    other chord sheets under it in `versions` and the song's tablature pages in
    `tabs`, best first. A song with tablature only is listed by its best tab.
    Guitar Pro files join their song's card in `gp_files` (best three); a song
    with Guitar Pro files only is left out, since Caspian can't open it itself.
    A part named in the query ("free bird solo") puts tabs of that part first,
    and asking for a tab or a part puts songs that have tablature first among
    equally good matches.
    """
    q = _words(song_query(query))
    asked = set(_words(query)) - set(q) if q != _words(query) else set()
    wanted = asked & _PART_WORDS
    wants_tab = bool(asked - {"chords", "chord"})

    def match(r: "SearchResult") -> int:
        return match_score(query, r, spellings)

    # A lyrics-only page has nothing to analyze: it goes after the matches that have chords.
    typed = set(_words(query))

    def by_artist(r: "SearchResult") -> bool:
        # Among equal matches, the artist that was typed: "So What Miles Davis"
        # is Davis's, not Pink's, though both titles are "So What".
        artist = _words(r.artist)
        return bool(artist) and all(w in typed for w in artist)

    def exact(r: "SearchResult") -> bool:
        # A title spelled as typed before one that is a typo away ("hello", "hallo").
        title = _words(r.title)
        return title == q or all(w in title + _words(r.artist) for w in q)

    def covered(r: "SearchResult") -> int:
        # Among equal matches, the title that covers more of the query: for
        # "שיר אהבה בדואי יהודית רביץ", Broza's שיר אהבה בדואי before Jane
        # Bordeaux's "שיר אהבה" (live, 13 Dec 2026).
        # Only titles that are the start or end of the query count here.
        title = _words(r.title)
        whole = q if q else _words(query)
        if 2 <= len(title) < len(whole) and title in (whole[:len(title)], whole[-len(title):]):
            return len(title)
        return 0

    ranked = sorted(
        results,
        key=lambda r: (match(r), covered(r), by_artist(r), exact(r), r.kind != "lyrics", r.quality_score()),
        reverse=True,
    )
    # Guitar Pro files are not cards of their own: each joins its song's card (below).
    gp: dict[tuple, list[SearchResult]] = {}
    songs: dict[tuple, list[SearchResult]] = {}
    for r in ranked:
        key = (r.source, tuple(_words(r.title)), tuple(_words(r.artist)))
        if r.kind == "gp":
            gp.setdefault(key, []).append(r.model_copy())
            continue
        songs.setdefault(key, []).append(r.model_copy(update={"versions": [], "tabs": [], "gp_files": []}))
    # A song's tablature is often filed under a longer title ("Shine On You
    # Crazy Diamond Part I - V"): a chord sheet with no tab of its own also
    # lists the same artist's tabs whose title is its title plus a subtitle.
    # A tab-only song taken in that way is no longer listed on its own card.
    absorbed: set[tuple] = set()
    for (src, title, artist), group in songs.items():
        if any(r.kind == "tab" for r in group) or not any(r.kind != "tab" for r in group):
            continue
        for key2, other in songs.items():
            src2, title2, artist2 = key2
            if src2 == src and artist2 == artist and _subtitled(list(title2), list(title)):
                group.extend(r.model_copy() for r in other if r.kind == "tab")
                if all(r.kind == "tab" for r in other):
                    absorbed.add(key2)
        tabs = sorted((r for r in group if r.kind == "tab"), key=lambda r: r.quality_score(), reverse=True)
        group[:] = [r for r in group if r.kind != "tab"] + tabs
    for key in absorbed:
        del songs[key]
    out: list[SearchResult] = []
    for key, group in songs.items():
        chords = [r for r in group if r.kind != "tab"]
        tabs = [r for r in group if r.kind == "tab"]
        tabs.sort(key=lambda r: r.part in wanted, reverse=True)  # stable: best first within each
        if chords:
            best = chords[0]
            best.versions, best.tabs = chords[1:], tabs
        else:
            best = tabs[0]
            best.tabs = tabs[1:]
        best.gp_files = sorted(gp.get(key, []), key=lambda r: r.quality_score(), reverse=True)[:_MAX_GP_FILES]
        best.match = match(best)
        out.append(best)
    if wants_tab:
        # Stable: keeps the order above within each group.
        out.sort(key=lambda r: (match(r), covered(r), by_artist(r), r.kind == "tab" or bool(r.tabs)), reverse=True)
    else:
        # A song's chord sheet before another site's tab-only page of it when no tab
        # was asked for (live sweep 13 Dec 2026: יש לי סיכוי listed UG's tab above
        # Tab4u's chords).
        out.sort(key=lambda r: (match(r), covered(r), by_artist(r), r.kind != "tab"), reverse=True)
    return out[:limit]
