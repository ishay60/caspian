"""Tab4u chord sheet source adapter.

Song page layout (2026): ``#songContentTPL`` holds ``<table>`` blocks separated
by ``<br>``. Each row is one ``<td>``:

- ``td.chords``    chord row over Hebrew lyrics (rendered LTR, right-aligned)
- ``td.chords_en`` chord row over English lyrics (LTR, left-aligned)
- ``td.song``      a lyrics row, a section header ("פזמון:", "Chorus:"),
                   or a fingering legend ("C9: x32030")
- ``td.tabs``      one string of a tablature staff per row (kept with its section)

Chord rows are emitted verbatim (``&nbsp;`` → space) so chord columns match the
page; the converter applies the RTL rule for rows paired with Hebrew lyrics.
"""

from __future__ import annotations

import asyncio
import re
from urllib.parse import urljoin

import httpx

from caspian.sources.safe_url import guard_redirects
from bs4 import BeautifulSoup, Tag

from ..parsing.section_detector import detect_section
from ..parsing.tab_reader import is_staff_line
from .base import ChordSheetSource, RawChordSheet, RawSection, SearchResult

BASE_URL = "https://www.tab4u.com"

# Fingering legend shown above some songs, e.g. "F6: 131231", "C9: x32030"
_CHORD_DEF = re.compile(r"^[A-G]\S*:\s*[0-9xX]{4,}$")


class Tab4uSource(ChordSheetSource):
    """Tab4u.com chord sheet source."""

    def __init__(self):
        self.base_url = BASE_URL
        self.client = httpx.AsyncClient(
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/131.0.0.0 Safari/537.36"
                ),
            },
            timeout=30.0,
            follow_redirects=True,
            # Every request, redirects included, stays on the chord sites (SSRF, 2026-12-14).
            event_hooks=guard_redirects(),
        )
        self.rate_limit_delay = 2.5
        self._last_request_time = 0.0

    async def _rate_limit(self):
        now = asyncio.get_event_loop().time()
        elapsed = now - self._last_request_time
        if elapsed < self.rate_limit_delay:
            await asyncio.sleep(self.rate_limit_delay - elapsed)
        self._last_request_time = asyncio.get_event_loop().time()

    async def search(self, query: str, limit: int = 10) -> list[SearchResult]:
        if not query or not query.strip():
            raise ValueError("Search query cannot be empty")

        await self._rate_limit()

        try:
            response = await self.client.get(
                f"{self.base_url}/resultsSimple",
                params={"tab": "songs", "q": query.strip()},
            )
            response.raise_for_status()
        except httpx.HTTPError as e:
            raise httpx.HTTPError(f"Tab4u search failed: {e}") from e

        return parse_search_results(response.text, str(response.url), limit)

    async def fetch(self, url: str) -> RawChordSheet:
        if not url or not url.strip():
            raise ValueError("URL cannot be empty")

        await self._rate_limit()

        try:
            response = await self.client.get(url)
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise ValueError(f"Song not found: {url}") from e
            raise

        return parse_song_page(response.text, url)

    async def close(self):
        await self.client.aclose()


def parse_search_results(html: str, page_url: str, limit: int = 10) -> list[SearchResult]:
    """Parse a ``/resultsSimple?tab=songs`` page."""
    soup = BeautifulSoup(html, "lxml")
    results: list[SearchResult] = []
    for link in soup.select("a.ruSongLink"):
        title = link.select_one(".sNameI19")
        artist = link.select_one(".aNameI19")
        if not title or not link.get("href"):
            continue
        # Tab4u marks a page that has only the lyrics with "ללא אקורדים".
        no_chords = link.select_one(".noChordsWarn") is not None
        results.append(
            SearchResult(
                source="tab4u",
                # Tab4u renders "Title /" before the artist name
                title=title.get_text(strip=True).removesuffix("/").strip(),
                artist=artist.get_text(strip=True) if artist else "Unknown",
                url=urljoin(page_url, link["href"]),
                has_bars=False,
                kind="lyrics" if no_chords else "chords",
            )
        )
        if len(results) >= limit:
            break
    return results


def parse_song_page(html: str, url: str) -> RawChordSheet:
    """Parse a Tab4u song page into a RawChordSheet."""
    soup = BeautifulSoup(html, "lxml")
    content = soup.select_one("#songContentTPL")
    if content is None:
        raise ValueError(f"Failed to parse Tab4u page (no song content): {url}")

    # <h1>אקורדים לשיר {title} של <a class="artistTitle">{artist}</a></h1>
    # Duets: ... של <a>{artist 1}</a> ו<a>{artist 2}</a>
    h1 = soup.select_one("h1")
    names = [a.get_text(strip=True) for a in h1.select("a.artistTitle")] if h1 else []
    artist = " ו".join(names) or "Unknown"
    title = h1.get_text(" ", strip=True) if h1 else "Unknown"
    if names:
        title = title.rpartition(f" של {names[0]}")[0] or title
    title = title.removeprefix("אקורדים לשיר ").strip()

    sections = _parse_blocks(_blocks(content))
    return RawChordSheet(
        title=title,
        artist=artist,
        key=None,  # Tab4u does not state the key
        sections=sections,
        source_url=url,
        raw_text="\n".join(line for s in sections for line in s.lines),
    )


def _blocks(content: Tag) -> list[list[tuple[str, str]]]:
    """Group rows into visual blocks (tables between <br> tags)."""
    blocks: list[list[tuple[str, str]]] = [[]]
    for child in content.children:
        if not isinstance(child, Tag):
            continue
        if child.name == "br":
            blocks.append([])
        elif child.name == "table":
            blocks[-1].extend(r for td in child.select("td") if (r := _row(td)))
    return [b for b in blocks if b]


def _row(td: Tag) -> tuple[str, str] | None:
    """Classify a row as ("chords" | "lyrics" | "header" | "tab", text), or None to skip."""
    classes = td.get("class") or []
    # Collapsible HTML whitespace goes; &nbsp; padding is layout, keep it as spaces
    text = td.get_text().strip(" \t\r\n").replace("\xa0", " ")
    stripped = text.strip()
    if not stripped:
        return None
    if "chords" in classes or "chords_en" in classes:
        return ("chords", text)
    if "tabs" in classes:
        # One string of a tab staff ("e|-3---|"); other text in a tabs cell is dropped.
        return ("tab", stripped) if is_staff_line(stripped) else None
    if "song" not in classes or _CHORD_DEF.match(stripped):
        return None  # fingering legend
    # ponytail: a short lyric line ending in ":" reads as a header; Tab4u has no header markup
    if detect_section(stripped) or (stripped.endswith(":") and len(stripped.split()) <= 3):
        return ("header", stripped.rstrip(":").strip())
    return ("lyrics", text)


def _parse_blocks(blocks: list[list[tuple[str, str]]]) -> list[RawSection]:
    """Split blocks into sections.

    A header opens a section named exactly as on the page. A block without a
    header continues the current section if that section is still empty (header
    in its own block, e.g. "Chorus:") or if both are instrumental (e.g. a solo
    spread over several blocks); otherwise it opens an unnamed section, because
    Tab4u does not label it.
    """
    sections: list[RawSection] = []
    current: RawSection | None = None
    has_lyrics = False

    for rows in blocks:
        block_has_lyrics = any(kind == "lyrics" for kind, _ in rows)
        tab_only = all(kind == "tab" for kind, _ in rows)
        # A block of tablature alone stays with the section it follows.
        if rows[0][0] != "header" and (current is None or (
            not tab_only and current.lines and (has_lyrics or block_has_lyrics)
        )):
            current, has_lyrics = RawSection(name=""), False
            sections.append(current)
        in_staff = False
        for kind, text in rows:
            if kind == "tab":
                if not in_staff:
                    # A new staff: remember where it sits among the section's lines.
                    if current.tabs:
                        current.tabs.append("")
                    current.tab_anchors.append(len(current.lines))
                current.tabs.append(text)
                in_staff = True
                continue
            in_staff = False
            if kind == "header":
                current, has_lyrics = RawSection(name=text), False
                sections.append(current)
            else:
                current.lines.append(text)
                has_lyrics = has_lyrics or kind == "lyrics"

    return sections
