"""Ultimate Guitar chord sheet source adapter."""

from __future__ import annotations

import asyncio
import html as html_module
import json
import re

import httpx

from caspian.sources.safe_url import guard_redirects

from ..parsing.tab_reader import is_staff_line
from ..theory.pitch import note_name, parse_note_name
from .base import ChordSheetSource, RawChordSheet, RawSection, SearchResult, song_query

_STORE_RE = re.compile(r'<div\s+class="js-store"\s+data-content="([^"]*)"')
_CH_RE = re.compile(r"\[ch\]([^\[]*?)\[/ch\]")  # [^[]: one unclosed [ch] made each later one scan to the end (n^2, audit 15 Dec 2026)
_HEADER_RE = re.compile(r"\[(?!/?(?:tab|ch)\])([^\[\]]+)\](.*)")
_TAB_STAFF_RE = re.compile(r"^[A-Ga-g][#b]?\s*\|.*-")  # e|---0---| tablature
# Chord-fingering legend: "E*     x79997", "F#m*   x9(11)(11)(10)9" (tags removed)
_LEGEND_RE = re.compile(r"\s*[A-G]\S*\s+(?:[xX0-9]|\(\d{1,2}\)){6}\s*")
# "[ch]D[/ch]  = [ch]E[/ch]": a table of the chords in another capo position or key
# (Hey Jude, ver 7, lists four of them under the song), not part of the song.
_EQUIVALENCE_RE = re.compile(r"\s*\[ch\][^\[]+\[/ch\]\s*(?:=|->|→)\s*\[ch\][^\[]+\[/ch\]\s*")
_METER_RE = re.compile(r"\(?\d{1,2}/\d{1,2}\)?")  # "(2/4)": a time change, not words


def _extract_store(html: str) -> dict:
    """Return the page data embedded in UG's js-store div."""
    match = _STORE_RE.search(html)
    if not match:
        raise ValueError("Could not find js-store data in page")
    return json.loads(html_module.unescape(match.group(1)))["store"]["page"]["data"]


_KINDS = {"Chords": "chords", "Tabs": "tab", "Pro": "gp"}


def parse_search_page(html: str, limit: int = 10) -> list[SearchResult]:
    """Parse a UG search page, keeping user "Chords" sheets, "Tabs" pages and "Pro" (Guitar Pro) files.

    Chords and Tabs are text pages anyone can open. A "Pro" row is a user's
    Guitar Pro file (kind "gp"), listed so the user can get it from UG; it is
    not fetched. UG's own Official/TabPro entries (a marketing_type, no type)
    are paid; ukulele, bass, drums and video are other instruments.
    """
    results: list[SearchResult] = []
    for item in _extract_store(html).get("results", []):
        kind = _KINDS.get(item.get("type"))
        if not kind or item.get("marketing_type"):
            continue
        if (item.get("tab_access_type") or "public") != "public":
            continue
        results.append(
            SearchResult(
                source="ultimate_guitar",
                title=item["song_name"],
                artist=item["artist_name"],
                url=item["tab_url"],
                rating=float(item.get("rating") or 0.0),
                rating_count=int(item.get("votes") or 0),
                version=int(item.get("version") or 0),
                kind=kind,
                part=(item.get("part") or "").strip().lower() if kind == "tab" else "",
            )
        )
        if len(results) >= limit:
            break
    return results


def _shape_key(tonality: str, capo: int) -> str | None:
    """UG's tonality is the sounding key; the chords are capo shapes. Return the shape key."""
    if not tonality:
        return None
    if not capo:
        return tonality
    name, pitch = parse_note_name(tonality)
    return note_name(pitch - capo, prefer_sharp=False) + tonality[len(name):]


def _tuning(meta) -> list[str] | None:
    """The page's tuning, open strings low to high, unless it is standard.

    UG keeps it as meta.tuning = {"name": "Standard", "value": "E A D G B E"}
    (checked on a live tab page, 13 Dec 2026).
    """
    if not isinstance(meta, dict) or not isinstance(meta.get("tuning"), dict):
        return None
    names = str(meta["tuning"].get("value") or "").split()
    if not names or names in (["E", "A", "D", "G", "B", "E"], ["E", "A", "D", "G"]):
        return None
    try:
        for n in names:
            parse_note_name(n)
    except ValueError:
        return None
    return names


def parse_tab_page(html: str, url: str) -> RawChordSheet:
    """Parse a UG tab page into a RawChordSheet."""
    return parse_tab_data(_extract_store(html), url)


def parse_tab_data(data: dict, url: str) -> RawChordSheet:
    """Read UG's page data (store.page.data) into a RawChordSheet.

    The page keeps it in window.UGAPP.store.page.data once it has loaded
    (checked in a browser on a live chords page, 14 Dec 2026), which is
    where the "Send to Caspian" bookmark reads it from the user's own browser.
    """
    tab = data["tab"]
    tab_view = data["tab_view"]
    content = tab_view["wiki_tab"]["content"]
    meta = tab_view.get("meta") or {}
    capo = int(meta.get("capo") or 0) if isinstance(meta, dict) else 0
    tonality = tab.get("tonality_name") or ""
    if not tonality and "[ch]" not in content:
        # A tab page states no key; the song's other versions listed on the page may.
        tonality = next(
            (v["tonality_name"] for v in tab_view.get("versions") or []
             if isinstance(v, dict) and v.get("tonality_name")), "")
    return RawChordSheet(
        title=tab["song_name"],
        artist=tab["artist_name"],
        key=_shape_key(tonality, capo),
        capo=capo,
        tuning=_tuning(meta),
        sections=read_ug_content(content),
        source_url=url,
        raw_text=content,
    )


def _chord_row(line: str) -> str:
    """The line as UG shows it, keeping only the chords, each at its column.

    Bar marks, "%", "x2" and other text become spaces, so the row is pure
    chords and the converter can put each one over the right lyric word.
    """
    row = ""
    col = 0  # column on screen (tags take no space)
    pos = 0
    for m in _CH_RE.finditer(line):
        col += m.start() - pos
        chord = m.group(1).strip()
        if chord[:1] in "ABCDEFG":
            gap = col - len(row)
            row += (" " * gap if gap > 0 else " " if row else "") + chord
        col += len(m.group(1))
        pos = m.end()
    return row


def _is_legend(line: str) -> bool:
    return bool(_LEGEND_RE.fullmatch(line.replace("[ch]", "").replace("[/ch]", "")))


def _is_words(line: str) -> bool:
    """A line that could be lyrics: not blank, a header, a chord row, tablature or a marker."""
    s = line.strip()
    return bool(s) and "[ch]" not in s and not _HEADER_RE.fullmatch(s) \
        and not _TAB_STAFF_RE.match(s) and not _METER_RE.fullmatch(s) and not _is_legend(s)


def _sung_between_chords(lines: list[str], i: int) -> bool:
    """True if the free text at lines[i-1] reads as words sung between chord
    lines: it's plain words ("Strawberry fields", not "|  = LINK  |" or
    "You can also arpeggiate the chords:"), and the section goes on, through
    blank lines and more such words, to a chord row with lyrics under it."""
    text = lines[i - 1].strip()
    if "|" in text or text.endswith(":"):
        return False
    j = i
    while j < len(lines) and (not lines[j].strip() or (_is_words(lines[j]) and "|" not in lines[j])):
        j += 1
    if j >= len(lines) or "[ch]" not in lines[j] or _HEADER_RE.fullmatch(lines[j].strip()) or _is_legend(lines[j]):
        return False
    return j + 1 < len(lines) and _is_words(lines[j + 1])


_LABEL_WORD = re.compile(r"[^\W\d_]{3,}")


def _is_label(line: str) -> bool:
    """A short caption over a staff on a tab page ("Solo", "Verse 1:", "Allen Collins solo").

    Not the marks tabs put over a staff: rhythm counts, palm-mute lines and
    chord names are spread out along the staff, so they have wide gaps.
    """
    s = line.strip()
    # A longer line is a lyric or a note to the player, not a part's name.
    return 0 < len(s) <= 40 and len(s.split()) <= 4 and "  " not in s and bool(_LABEL_WORD.search(s)) \
        and sum(c.isalpha() or c.isspace() for c in s) >= len(s) * 0.6


def _strip_markup(line: str) -> str:
    return re.sub(r"\[/?ch\]", "", line)


_PLAIN_CHORD_TOKEN = re.compile(r"\S+")


def read_ug_content(content: str) -> list[RawSection]:
    """The page's sections, chords UG left untagged included. Used for a fresh
    page and for a cached page read again, so both read the same."""
    return parse_ug_content(_mark_plain_chords(content))


def _mark_plain_chords(content: str) -> str:
    """Tag the chords UG's own tagger left bare.

    UG wraps only the chord names it recognises in [ch] tags. Old sheets in
    Brazilian cifras (Desafinado, tab 33755: D7M/F#, Fo, F#m7/5b) get a few
    tags, often only some names on a line, so the reader, which takes only
    tagged chords, kept 4 rows of the song. A line that is all chords once its
    tags are stripped is re-tagged in full. Lines with no tags at all are
    tagged too when the page shows UG missed names (a partly tagged chord
    line), or when it reads as chords over lyrics and has more bare chord rows
    than tagged ones. Chord-diagram legends and tablature are left alone.
    """
    from caspian.parsing.chords_over_lyrics import looks_like_chords_over_lyrics
    from caspian.sources.converter import _is_chord_line

    lines = content.split("\n")

    def chord_line(ln: str) -> bool:
        plain = _strip_markup(ln)
        return not _is_legend(ln) and not is_staff_line(plain) and _is_chord_line(plain)

    def has_bare_chord(ln: str) -> bool:
        return any(t[:1] in "ABCDEFG" for t in _strip_tagged(ln).split())

    partial = [i for i, ln in enumerate(lines) if "[ch]" in ln and chord_line(ln) and has_bare_chord(ln)]
    bare = [i for i, ln in enumerate(lines) if "[ch]" not in ln and chord_line(ln)]
    tagged = sum(1 for ln in lines if "[ch]" in ln and not _is_legend(ln))
    retag = list(partial)
    if bare and (partial or (len(bare) > tagged
                             and looks_like_chords_over_lyrics(_strip_markup(content)))):
        retag += bare
    for i in retag:
        lines[i] = _PLAIN_CHORD_TOKEN.sub(
            lambda m: f"[ch]{m.group(0)}[/ch]" if m.group(0)[:1] in "ABCDEFG" else m.group(0),
            _strip_markup(lines[i]))
    return "\n".join(lines)


def _strip_tagged(line: str) -> str:
    """The line without its tagged chords: what UG's tagger left bare."""
    return re.sub(r"\[ch\][^\[]*?\[/ch\]", " ", line)


def parse_ug_content(content: str) -> list[RawSection]:
    """Split UG wiki_tab markup into sections of chord rows and lyric lines.

    Only text inside [ch]...[/ch] is a chord, so lyrics, chord-diagram legends and
    tablature can never be mistaken for chords. A chord row keeps each chord at
    its column; the lyric line under it (if any) follows as-is. A lyric line with
    no chord over it ("Strawberry fields") is kept when it sits between lyric
    lines of the section; other free text (notes, legends, tablature) is dropped.
    """
    sections: list[RawSection] = []
    current: RawSection | None = None
    # Some pages keep HTML entities in the text ("&gt;", "&amp;"): show the characters.
    content = html_module.unescape(content)
    lines = content.replace("\r\n", "\n").replace("[tab]", "").replace("[/tab]", "").split("\n")

    # A tab page (no chords at all): its captions name the parts ("Solo").
    tab_only = "[ch]" not in content

    after_words = False  # the last line kept in the section is lyrics
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if tab_only and _is_label(line) and not _HEADER_RE.fullmatch(line.strip()) \
                and not is_staff_line(line):
            j = i
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and is_staff_line(lines[j]):
                current = RawSection(name=line.strip().strip("|").strip().rstrip(":").strip())
                sections.append(current)
                continue
        if is_staff_line(_strip_markup(line)):
            # Tablature: kept as written, with the section it sits in.
            if current is None:
                current = RawSection(name="Tab")
                sections.append(current)
            if i < 2 or not is_staff_line(_strip_markup(lines[i - 2])):
                # A new staff: remember where it sits among the section's lines.
                if current.tabs:
                    current.tabs.append("")
                current.tab_anchors.append(len(current.lines))
            current.tabs.append(_strip_markup(line).rstrip())
            continue
        header = _HEADER_RE.fullmatch(line.strip())
        if header:
            current = RawSection(name=header.group(1).strip().rstrip(":").strip())
            sections.append(current)
            line = header.group(2)
            after_words = False
        elif _is_legend(line) or _EQUIVALENCE_RE.fullmatch(line):
            continue  # "[ch]E7[/ch]   x79797" or "[ch]D[/ch] = [ch]E[/ch]": not part of the song

        row = _chord_row(line)
        if not row.strip():
            if not header and current is not None and after_words \
                    and _is_words(line) and _sung_between_chords(lines, i):
                current.lines.append(line.rstrip())
                after_words = True
            continue  # free text, legends, tablature

        if current is None:
            current = RawSection(name="Tab")
            sections.append(current)
        current.lines.append(row)
        after_words = False

        nxt = lines[i] if i < len(lines) else ""
        if _is_words(nxt):
            current.lines.append(nxt.replace("|", " ").rstrip())
            after_words = True
            i += 1

    return sections


class UltimateGuitarSource(ChordSheetSource):
    """Ultimate Guitar chord sheet source (scrapes the js-store JSON embedded in pages)."""

    def __init__(self):
        self.base_url = "https://www.ultimate-guitar.com"
        self.client = httpx.AsyncClient(
            headers={
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.5",
                # No "br": UG serves brotli when offered, and httpx can't decode it
                # without the optional brotli package, which silently broke parsing.
                "Accept-Encoding": "gzip, deflate",
            },
            timeout=30.0,
            follow_redirects=True,
            # Every request, redirects included, stays on the chord sites (SSRF, 2026-12-14).
            event_hooks=guard_redirects(),
        )
        self.rate_limit_delay = 5.0
        self._last_request_time = 0.0

    async def _rate_limit(self):
        now = asyncio.get_event_loop().time()
        elapsed = now - self._last_request_time
        if elapsed < self.rate_limit_delay:
            await asyncio.sleep(self.rate_limit_delay - elapsed)
        self._last_request_time = asyncio.get_event_loop().time()

    async def search(self, query: str, limit: int = 10) -> list[SearchResult]:
        """Chord sheets and tablature pages for the query.

        UG lists them under separate types (300 = Chords, 200 = Tab, 500 =
        Guitar Pro), so all are asked for at the same time. Whatever answers is
        returned (each page once); if none does, the first error is raised.
        """
        if not query or not query.strip():
            raise ValueError("Search query cannot be empty")

        await self._rate_limit()
        value = song_query(query.strip())
        pages = await asyncio.gather(
            *(self._search_page(value, kind, limit) for kind in ("300", "200", "500")),
            return_exceptions=True,
        )
        errors = [p for p in pages if isinstance(p, BaseException)]
        if len(errors) == len(pages):
            raise errors[0]
        # Some kinds failed: the results are incomplete and must not be kept as
        # the answer (search_songs doesn't cache them).
        self.partial = bool(errors)
        found = [r for p in pages if not isinstance(p, BaseException) for r in p]
        return list({r.url: r for r in reversed(found)}.values())[::-1]

    async def _search_page(self, value: str, kind: str, limit: int) -> list[SearchResult]:
        response = await self.client.get(
            f"{self.base_url}/search.php",
            params={"search_type": "title", "value": value, "type": kind},
        )
        if response.status_code == 404:
            return []  # UG answers 404 when nothing of this type matches
        response.raise_for_status()
        return parse_search_page(response.text, limit)

    async def fetch(self, url_or_id: str) -> RawChordSheet:
        if not url_or_id:
            raise ValueError("Invalid URL or tab ID")

        await self._rate_limit()
        try:
            response = await self.client.get(url_or_id)
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise ValueError(f"Tab not found: {url_or_id}") from e
            raise
        try:
            return parse_tab_page(response.text, url_or_id)
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            raise ValueError(f"Failed to parse tab data: {e}") from e

    async def close(self):
        await self.client.aclose()
