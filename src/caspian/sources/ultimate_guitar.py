"""Ultimate Guitar chord sheet source adapter."""

from __future__ import annotations

import asyncio
import html as html_module
import json
import re

import httpx

from ..theory.pitch import note_name, parse_note_name
from .base import ChordSheetSource, RawChordSheet, RawSection, SearchResult

_STORE_RE = re.compile(r'<div\s+class="js-store"\s+data-content="([^"]*)"')
_CH_RE = re.compile(r"\[ch\](.*?)\[/ch\]")
_HEADER_RE = re.compile(r"\[(?!/?(?:tab|ch)\])([^\[\]]+)\](.*)")
_TAB_STAFF_RE = re.compile(r"^[A-Ga-g][#b]?\s*\|.*-")  # e|---0---| tablature


def _extract_store(html: str) -> dict:
    """Return the page data embedded in UG's js-store div."""
    match = _STORE_RE.search(html)
    if not match:
        raise ValueError("Could not find js-store data in page")
    return json.loads(html_module.unescape(match.group(1)))["store"]["page"]["data"]


def parse_search_page(html: str, limit: int = 10) -> list[SearchResult]:
    """Parse a UG search page, keeping only plain user "Chords" sheets."""
    results: list[SearchResult] = []
    for item in _extract_store(html).get("results", []):
        # Official/Pro entries have type None or "Pro"; tabs/ukulele/etc. other types.
        if item.get("type") != "Chords" or item.get("marketing_type"):
            continue
        results.append(
            SearchResult(
                source="ultimate_guitar",
                title=item["song_name"],
                artist=item["artist_name"],
                url=item["tab_url"],
                rating=float(item.get("rating") or 0.0),
                rating_count=int(item.get("votes") or 0),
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


def parse_tab_page(html: str, url: str) -> RawChordSheet:
    """Parse a UG tab page into a RawChordSheet."""
    data = _extract_store(html)
    tab = data["tab"]
    tab_view = data["tab_view"]
    content = tab_view["wiki_tab"]["content"]
    meta = tab_view.get("meta") or {}
    return RawChordSheet(
        title=tab["song_name"],
        artist=tab["artist_name"],
        key=_shape_key(tab.get("tonality_name") or "", int(meta.get("capo") or 0)),
        sections=parse_ug_content(content),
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


def parse_ug_content(content: str) -> list[RawSection]:
    """Split UG wiki_tab markup into sections of chord rows and lyric lines.

    Only text inside [ch]...[/ch] is a chord, so lyrics, chord-diagram legends and
    tablature can never be mistaken for chords. A chord row keeps each chord at
    its column; the lyric line under it (if any) follows as-is.
    """
    sections: list[RawSection] = []
    current: RawSection | None = None
    lines = content.replace("\r\n", "\n").replace("[tab]", "").replace("[/tab]", "").split("\n")

    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        header = _HEADER_RE.fullmatch(line.strip())
        if header:
            current = RawSection(name=header.group(1).strip())
            sections.append(current)
            line = header.group(2)

        row = _chord_row(line)
        if not row.strip():
            continue  # free text, lyrics without chords, legends, tablature

        if current is None:
            current = RawSection(name="Tab")
            sections.append(current)
        current.lines.append(row)

        nxt = lines[i] if i < len(lines) else ""
        if nxt.strip() and "[ch]" not in nxt and not _HEADER_RE.fullmatch(nxt.strip()) and not _TAB_STAFF_RE.match(nxt.strip()):
            current.lines.append(nxt.replace("|", " ").rstrip())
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
        if not query or not query.strip():
            raise ValueError("Search query cannot be empty")

        await self._rate_limit()
        response = await self.client.get(
            f"{self.base_url}/search.php",
            params={"search_type": "title", "value": query.strip(), "type": "300"},
        )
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
