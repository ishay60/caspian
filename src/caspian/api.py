"""FastAPI backend for Caspian harmonic analysis."""

from __future__ import annotations

import re

import asyncio
import time
import json as _json
import os
import urllib.parse
import urllib.request
from pathlib import Path

from fastapi import Depends, FastAPI, Header, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from fastapi import HTTPException

from caspian.sources.base import SearchResult, match_score, rank_results, song_query, title_guesses
from caspian.sources.transliterate import is_latin_query, model_spellings, to_hebrew
from caspian.sources.ultimate_guitar import UltimateGuitarSource, parse_ug_content, read_ug_content
from caspian.sources.tab4u import Tab4uSource
from caspian.sources.converter import convert_raw_to_song_input, raw_to_editable_text
from caspian.sources.sheet_scanner import scan_sheet_image, scan_result_to_input_text, SheetScanError

from datetime import datetime, timedelta

import logging

from caspian.analysis.key_detector import stated_key_is_plausible
from caspian.analysis.llm_analysis import (
    LLMBusyError,
    LLMNotConfiguredError,
    generate_llm_analysis,
    get_free_llm_providers,
)
from caspian.completion.chord_completion import chord_completions
from caspian.substitution.engine import suggest_substitutions
from caspian.parsing.chord_parser import parse_chord
from caspian.parsing.registry import get_global_registry
from caspian.analysis.analyzer import analyze_song, analyze_section
from caspian.analysis.key_split import split_at_key_changes
from caspian.models.chord import ChordQuality
from caspian.models.key import Key
from caspian.models.input import ChordInput, SectionInput, SongInput
from caspian.parsing.tab_reader import find_staves, tuning_from_names
from caspian.analysis.tab_notes import melody_against_chords, summarize_staff
from caspian.analysis.tab_key import estimate_key
from caspian.models.analysis import (
    BarAnalysis,
    BassNote,
    ChordAnalysis,
    ChromaticRun,
    SectionAnalysis,
    SongAnalysis,
)
from caspian.theory.pitch import note_name_in_chord, note_name_in_key
from caspian.sources.capo import capo_from_text
from caspian.sources.cache import DiskCache, SearchCache
from caspian.sources.safe_url import TAB4U, ULTIMATE_GUITAR, site_of
from caspian.db import JsonFileSongRepository, SongDocument
from caspian.db.ids import BadIdError
from caspian.auth import JsonFileUserRepository
from caspian.auth.middleware import get_current_user
from caspian.auth.service import register as auth_register, login as auth_login

app = FastAPI(
    title="Caspian", description="Hebrew harmonic analysis API",
    # No public API explorer on the live site.
    docs_url=None if os.getenv("FLY_APP_NAME") else "/docs",
    redoc_url=None, openapi_url=None if os.getenv("FLY_APP_NAME") else "/openapi.json",
)


@app.exception_handler(BadIdError)
async def _bad_id(request: Request, exc: BadIdError):
    return JSONResponse(status_code=404, content={"detail": "Not found"})

# Fetched chord sheets, on the Fly volume (/app/.data) so they survive deploys.
cache = DiskCache(".data/chord_sheets")
# Each site's search answers by query, for a day (Tab4u is slow from Fly).
search_cache = SearchCache(".data/search_results")

# Initialize song repository
song_repo = JsonFileSongRepository()

# Initialize user repository
user_repo = JsonFileUserRepository()

_allowed_origins = [
    o.strip()
    for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Request / Response models ---


# Longest text the analyzer takes (characters) and most chords in one song.
# The analysis grows with the song: a 2 MB paste kept the server's only CPU busy
# for minutes (security audit, 15 Dec 2026). A long real sheet is 5-30 KB with
# a few hundred chords.
MAX_TEXT = 200_000
MAX_SONG_CHORDS = 1500


class AnalyzeRequest(BaseModel):
    text: str = Field(max_length=MAX_TEXT)


class AnalyzeSectionRequest(BaseModel):
    section_name: str = Field(max_length=200)
    chord_symbols: list[str] = Field(max_length=MAX_SONG_CHORDS)
    key_root_name: str
    key_mode: str


class InterpretationResponse(BaseModel):
    type: str
    detail: str
    confidence: float


class ChordAnalysisResponse(BaseModel):
    symbol: str
    root_name: str
    root: int
    quality: str
    bass_name: str
    bass: int
    pitches: list[int]
    is_inverted: bool
    roman_numeral: str
    is_diatonic: bool
    diatonic_in_scales: list[str]
    interpretations: list[InterpretationResponse]
    bass_motion_from_previous: str | None
    common_tones_with_previous: list[str]
    common_tones_with_next: list[str]
    deceptive_resolution: str | None
    secondary_dominant: str | None
    harmonic_function: str | None = None  # "tonic" | "subdominant" | "dominant"
    # Set when the section moves through keys and this chord is in another one.
    local_key: SectionKeyResponse | None = None
    local_numeral: str | None = None
    local_diatonic: bool = False
    # The mode this chord is a signature chord of ("mixolydian" for bVII), if any.
    mode_signature: str | None = None


class BassNoteResponse(BaseModel):
    pitch: int
    name: str
    chord_symbol: str
    position: int
    motion_from_previous: str | None


class ChromaticRunResponse(BaseModel):
    notes: list[str]
    direction: str
    start_position: int
    length: int


class PatternResponse(BaseModel):
    type: str
    detail: str
    positions: list[int]


class ChordLyricsLineResponse(BaseModel):
    chords: list[tuple[int, str]]  # (column_position, chord_symbol)
    lyrics: str
    aligned: bool = True


class BarAnalysisResponse(BaseModel):
    bar_index: int
    chord_analyses: list[ChordAnalysisResponse]
    harmonic_rhythm: str  # "static" | "half-bar" | "per-beat" | "syncopated"
    has_riff: bool = False
    riff_analysis: str | None = None


class LineClicheResponse(BaseModel):
    notes: list[str]
    direction: str
    start_position: int
    chord_symbols: list[str]
    held_tones: list[str]


class CadenceResponse(BaseModel):
    type: str
    detail: str
    position: int
    numerals: str = ""


class SectionKeyResponse(BaseModel):
    root_name: str
    root: int
    mode: str
    scale_pitches: list[int]


class KeyChangeResponse(BaseModel):
    from_key: SectionKeyResponse
    to_key: SectionKeyResponse
    relation: str
    pivot_symbol: str | None = None
    pivot_from_numeral: str | None = None
    pivot_to_numeral: str | None = None


class KeyAreaResponse(BaseModel):
    key: SectionKeyResponse
    start: int
    end: int
    arrival: int | None = None
    approach: str


class KeyCycleResponse(BaseModel):
    interval: str
    keys: list[str]
    moves: list[str]
    start_root: int
    detail: str


class ModeResponse(BaseModel):
    mode: str            # mixolydian, dorian, lydian, aeolian, phrygian, phrygian_dominant
    tonic: int
    tonic_name: str
    signature: str       # numerals of the chords that show it, e.g. "bVII"


class SectionResponse(BaseModel):
    name: str
    chords: list[ChordAnalysisResponse]
    bass_line: list[BassNoteResponse]
    chromatic_runs: list[ChromaticRunResponse]
    patterns: list[PatternResponse]
    lines: list[ChordLyricsLineResponse] = []
    bars: list[BarAnalysisResponse] = []
    # The key this section's numerals are in; differs from the song key after a modulation.
    key: SectionKeyResponse | None = None
    key_change: KeyChangeResponse | None = None
    line_cliches: list[LineClicheResponse] = []
    cadences: list[CadenceResponse] = []
    key_areas: list[KeyAreaResponse] = []
    key_cycle: KeyCycleResponse | None = None
    mode: ModeResponse | None = None   # set when the section has a mode of its own


class KeyResponse(BaseModel):
    root_name: str
    root: int
    mode: str
    scale_pitches: list[int]


class ChordLyricPairResponse(BaseModel):
    chords: str
    lyrics: str


class TabEventResponse(BaseModel):
    bar: int
    # Where the notes fall in the bar, 0 to 1, from the tab's spacing.
    position: float = 0.0
    notes: list[str]
    frets: list[str]
    chord: str | None = None
    melody: str | None = None
    degree: str | None = None
    techniques: list[str] = []
    over_chord: str | None = None
    local_key: str | None = None
    key_degree: str | None = None
    in_key: bool | None = None
    chord_role: str | None = None


class MelodyFitResponse(BaseModel):
    """The tab's top notes against the chord under them and that bar's local key."""
    notes: int
    in_key: int
    chord_tones: int
    outside: list[str] = []


class TabResponse(BaseModel):
    """One tab staff read as notes (prototype)."""
    tuning: list[str]
    bars: int
    repeat: int
    events: list[TabEventResponse]
    chords: list[str] = []
    lines: list[str] = []   # the staff as written, to show it
    melody_fit: MelodyFitResponse | None = None
    # For a fetched sheet: the index of the section the staff sits in.
    section: int | None = None
    # How many of the section's lines come before the staff (None: after them all).
    line: int | None = None


class AnalyzeResponse(BaseModel):
    title: str
    artist: str
    key: KeyResponse
    sections: list[SectionResponse]
    segmentation_suggested: bool = False
    pairs: list[ChordLyricPairResponse] = []
    # Tab staves in the paste, read as notes. The chord sheet is parsed as before.
    tabs: list[TabResponse] = []
    # True when there were no chord symbols and the chords come from the tab's stacked notes.
    chords_from_tab: bool = False
    # True when the sheet states no key and has no chords: the key is a guess from the tab's notes.
    key_estimated: bool = False
    # The capo fret the fetched sheet names. The key and chords are the shapes
    # played; the song sounds this many half steps higher.
    capo: int = 0
    # "mixolydian" or "dorian": the mode the song sounds in, within its major/minor key.
    modal_color: str | None = None
    mode: ModeResponse | None = None


class LlmSectionNarrative(BaseModel):
    name: str
    narrative: str


class LlmAnalyzeResponse(BaseModel):
    sections: list[LlmSectionNarrative]
    overall_summary: str
    # Which free model wrote it, and whether it came from the write-up cache.
    model: str | None = None
    cached: bool = False


class DetectFormatRequest(BaseModel):
    text: str = Field(max_length=MAX_TEXT)
    format_hint: str | None = None


class PreviewSection(BaseModel):
    name: str
    chord_count: int
    first_chords: list[str]


class FormatPreview(BaseModel):
    key: str | None = None
    title: str | None = None
    artist: str | None = None
    sections: list[PreviewSection]


class DetectFormatResponse(BaseModel):
    format: str
    confidence: str  # 'high', 'medium', or 'low'
    preview: FormatPreview | None = None
    error: str | None = None


class SearchSongsResponse(BaseModel):
    query: str
    source: str
    results: list[SearchResult]
    total: int
    # Hebrew spellings also searched for a query typed in English letters.
    searched_as: list[str] = []
    # Sites that failed to answer (or are resting after failing): the results
    # come from the other site and from earlier searches kept in the cache.
    unavailable: list[str] = []


class FetchSheetResponse(BaseModel):
    source_url: str
    fetched_at: str
    analysis: AnalyzeResponse
    # The sheet as paste-box text, for a user who wants to correct it and keep their copy.
    input_text: str = ""


# --- Rate Limiting ---


def _client_ip(request: Request) -> str:
    # Behind Fly's proxy request.client is the proxy; Fly passes the visitor's IP
    # (https://fly.io/docs/networking/request-headers/).
    return request.headers.get("fly-client-ip") or (request.client.host if request.client else "unknown")


class RateLimiter:
    """Simple in-memory rate limiter for API endpoints."""

    def __init__(self, requests_per_minute: int = 20):
        self.requests_per_minute = requests_per_minute
        self.requests: dict[str, list[datetime]] = {}

    def allow(self, request: Request) -> bool:
        client_ip = _client_ip(request)
        now = datetime.now()
        if len(self.requests) > 10_000:
            # Forget visitors with nothing in the last minute, so the table can't grow forever.
            self.requests = {ip: t for ip, t in self.requests.items() if t and now - t[-1] < timedelta(minutes=1)}
        recent = [ts for ts in self.requests.get(client_ip, []) if now - ts < timedelta(minutes=1)]
        if len(recent) >= self.requests_per_minute:
            self.requests[client_ip] = recent
            return False
        self.requests[client_ip] = [*recent, now]
        return True


# Search-as-you-type asks each source separately, so a person typing makes a few
# requests per pause. ponytail: in-memory, per machine; fine while Fly runs one.
_rate_limiter = RateLimiter(requests_per_minute=60)
# Sign-in and sign-up: each try costs a bcrypt hash, and guessing passwords
# should be slow (OWASP Authentication Cheat Sheet, "Protect against automated attacks").
_auth_limiter = RateLimiter(requests_per_minute=10)
# Send to Caspian keeps the last 50 pages for everyone; one visitor mustn't push the rest out.
_send_limiter = RateLimiter(requests_per_minute=20)
# Routes that run the analysis (up to a few seconds of the one CPU each) or call
# another service: before 15 Dec 2026 they had no limit at all. Typing in the
# paste box asks detect-format at most every half second.
_HEAVY_PATHS = ("/api/analyze", "/api/detect-format", "/api/llm-analyze", "/api/send/", "/api/uberchord/")
_heavy_limiter = RateLimiter(requests_per_minute=90)
# A sheet photo is up to 10 MB, held in memory a few times over on a 256 MB machine.
_scan_limiter = RateLimiter(requests_per_minute=6)

# Largest request body, by path prefix (bytes). Uvicorn sets no limit, and every
# endpoint reads the whole body into memory on a 256 MB machine.
_BODY_LIMITS = (("/api/scan-sheet", 11 * 1024 * 1024),)
_BODY_LIMIT_DEFAULT = 2 * 1024 * 1024

# Sent with every answer. CSP: scripts only from this site (React escapes text,
# and this keeps a stray injected <script> from running and reading the sign-in
# token in localStorage); fonts from Google Fonts; wasm for the audio/pitch code.
# https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Strict-Transport-Security": "max-age=31536000",
    "Permissions-Policy": "camera=(), geolocation=(), microphone=(self)",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Content-Security-Policy": "; ".join([
        "default-src 'self'",
        "script-src 'self' 'wasm-unsafe-eval'",
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
        "font-src 'self' data: https://fonts.gstatic.com",
        "img-src 'self' data: blob:",
        "media-src 'self' data: blob:",
        "connect-src 'self' data: blob:",
        "worker-src 'self' blob:",
        "frame-ancestors 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "object-src 'none'",
    ]),
}


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    """Body size limit, then the security headers on every answer."""
    path = request.url.path
    limit = next((n for prefix, n in _BODY_LIMITS if path.startswith(prefix)), _BODY_LIMIT_DEFAULT)
    length = request.headers.get("content-length")
    if length is not None and (not length.isdigit() or int(length) > limit):
        response = JSONResponse(status_code=413, content={"detail": "Request too large."})
    elif length is None and request.method in ("POST", "PUT", "PATCH") and request.headers.get("transfer-encoding"):
        # A chunked body has no length to check up front: refuse it rather than read without a limit.
        response = JSONResponse(status_code=411, content={"detail": "Content-Length required."})
    else:
        response = await call_next(request)
    for k, v in SECURITY_HEADERS.items():
        response.headers.setdefault(k, v)
    return response


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    """Apply rate limiting to search/fetch API endpoints."""
    path = request.url.path
    limiter = (
        _rate_limiter if path.startswith(("/api/search", "/api/fetch"))
        else _auth_limiter if path in ("/api/auth/login", "/api/auth/register")
        else _send_limiter if path == "/api/send" and request.method == "POST"
        else _scan_limiter if path == "/api/scan-sheet"
        else _heavy_limiter if path.startswith(_HEAVY_PATHS)
        else None
    )
    if limiter is not None and not limiter.allow(request):
        # An HTTPException raised in middleware becomes a bare 500, so answer directly.
        return JSONResponse(
            status_code=429,
            content={"detail": "Too many requests in a minute. Wait a moment and try again."},
            headers={"Retry-After": "60"},
        )
    return await call_next(request)


# --- Serialization ---


def _serialize_analysis(analysis: SongAnalysis) -> AnalyzeResponse:
    key = analysis.key
    return AnalyzeResponse(
        title=analysis.title,
        artist=analysis.artist,
        key=KeyResponse(
            root_name=key.root_name,
            root=key.root,
            mode=key.mode,
            scale_pitches=list(key.scale_pitches),
        ),
        sections=[_serialize_section(s, key) for s in analysis.sections],
        modal_color=analysis.modal_color,
        mode=_mode(analysis.mode),
    )


def _mode(m) -> ModeResponse | None:
    if m is None:
        return None
    return ModeResponse(mode=m.mode, tonic=m.tonic, tonic_name=m.tonic_name, signature=m.signature)


def _section_key(k: Key) -> SectionKeyResponse:
    return SectionKeyResponse(root_name=k.root_name, root=k.root, mode=k.mode, scale_pitches=list(k.scale_pitches))


def _line_notes(notes: list[int], symbols: list[str], spell) -> list[str]:
    """A line cliché's notes spelled as its chords spell them (C-B-Bb over C, Cmaj7, C7).

    The line's n-th note is a note of its n-th chord. Spelled from the key, a
    chromatic note in C major came out A# where C7 has Bb (live, 13 Dec 2026).
    """
    out = []
    for i, n in enumerate(notes):
        try:
            c = parse_chord(symbols[i])
        except (IndexError, ValueError):
            out.append(spell(n))
            continue
        bass = c.bass_name if c.bass_name != c.root_name else ""
        out.append(note_name_in_chord(n, c.root_name, bass, c.quality == ChordQuality.AUGMENTED))
    return out


def _serialize_section(section: SectionAnalysis, key: Key) -> SectionResponse:
    # A section that modulated is spelled and numbered in its own key.
    key = section.key or key

    def spell(p: int) -> str:
        return note_name_in_key(p, key.scale_pitches, key.mode, key_root_name=key.root_name)

    chords = [_serialize_chord(ca, key) for ca in section.chords]
    # Diatonic chords are spelled in the key (F#maj7 -> Gbmaj7 in Bb minor):
    # spell the lyric lines' chords the same way, or the sheet can't find the
    # chord a name stands for, and shows it uncoloured.
    respelled = {ca.chord.symbol: c.symbol for ca, c in zip(section.chords, chords) if ca.chord.symbol != c.symbol}

    kc = section.key_change
    return SectionResponse(
        key=_section_key(key),
        key_change=KeyChangeResponse(
            from_key=_section_key(kc.from_key),
            to_key=_section_key(kc.to_key),
            relation=kc.relation,
            pivot_symbol=kc.pivot_symbol,
            pivot_from_numeral=kc.pivot_from_numeral,
            pivot_to_numeral=kc.pivot_to_numeral,
        ) if kc else None,
        line_cliches=[
            LineClicheResponse(
                notes=_line_notes(lc.notes, lc.chord_symbols, spell),
                direction=lc.direction,
                start_position=lc.start_position,
                chord_symbols=lc.chord_symbols,
                held_tones=[spell(n) for n in lc.held_tones],
            )
            for lc in section.line_cliches
        ],
        cadences=[CadenceResponse(type=c.type, detail=c.detail, position=c.position, numerals=c.numerals) for c in section.cadences],
        key_areas=[
            KeyAreaResponse(key=_section_key(a.key), start=a.start, end=a.end, arrival=a.arrival, approach=a.approach)
            for a in section.key_areas
        ],
        key_cycle=KeyCycleResponse(
            interval=section.key_cycle.interval, keys=section.key_cycle.keys,
            moves=section.key_cycle.moves, start_root=section.key_cycle.start_root,
            detail=section.key_cycle.detail,
        ) if section.key_cycle else None,
        mode=_mode(section.mode),
        name=section.name.strip(),  # "[ ]" in a paste: a section with no name
        chords=chords,
        bass_line=[_serialize_bass_note(bn, key) for bn in section.bass_line],
        chromatic_runs=[_serialize_chromatic_run(cr, key) for cr in section.chromatic_runs],
        patterns=[PatternResponse(type=p.type, detail=p.detail, positions=p.positions)
                  for p in section.patterns],
        lines=[ChordLyricsLineResponse(
                   chords=[(col, respelled.get(sym, sym)) for col, sym in cl.chords],
                   lyrics=cl.lyrics, aligned=cl.aligned)
               for cl in section.lines],
        bars=[_serialize_bar(bar, key) for bar in section.bars],
    )


def _serialize_bar(bar: BarAnalysis, key: Key) -> BarAnalysisResponse:
    return BarAnalysisResponse(
        bar_index=bar.bar_index,
        chord_analyses=[_serialize_chord(ca, key) for ca in bar.chord_analyses],
        harmonic_rhythm=bar.harmonic_rhythm,
        has_riff=bar.has_riff,
        riff_analysis=bar.riff_analysis,
    )


def _serialize_chord(ca: ChordAnalysis, key: Key) -> ChordAnalysisResponse:
    scale_pitches = key.scale_pitches
    mode = key.mode
    krn = key.root_name
    chord = ca.chord
    # Use key-appropriate spelling for diatonic chords (e.g. Bb not A# in Bb minor)
    if ca.is_diatonic:
        root_name = note_name_in_key(chord.root, scale_pitches, mode, key_root_name=krn)
        bass_name = note_name_in_key(chord.bass, scale_pitches, mode, key_root_name=krn)
        suffix = chord.symbol[len(chord.root_name):]
        if "/" in suffix and re.fullmatch(r"[A-G][#b]?", suffix.rsplit("/", 1)[1]):
            quality_part = suffix.rsplit("/", 1)[0]
            symbol = root_name + quality_part + "/" + bass_name
        else:
            symbol = root_name + suffix
    else:
        root_name = chord.root_name
        bass_name = chord.bass_name
        symbol = chord.symbol
    return ChordAnalysisResponse(
        symbol=symbol,
        root_name=root_name,
        root=chord.root,
        quality=chord.quality.value,
        bass_name=bass_name,
        bass=chord.bass,
        pitches=list(chord.pitches),
        is_inverted=chord.is_inverted,
        roman_numeral=ca.roman_numeral,
        is_diatonic=ca.is_diatonic,
        diatonic_in_scales=ca.diatonic_in_scales,
        interpretations=[
            InterpretationResponse(type=i.type, detail=i.detail, confidence=i.confidence)
            for i in ca.interpretations
        ],
        bass_motion_from_previous=ca.bass_motion_from_previous,
        common_tones_with_previous=[note_name_in_key(p, scale_pitches, mode, key_root_name=krn) for p in ca.common_tones_with_previous],
        common_tones_with_next=[note_name_in_key(p, scale_pitches, mode, key_root_name=krn) for p in ca.common_tones_with_next],
        deceptive_resolution=ca.deceptive_resolution,
        secondary_dominant=ca.secondary_dominant,
        harmonic_function=ca.harmonic_function,
        local_key=_section_key(ca.local_key) if ca.local_key else None,
        local_numeral=ca.local_numeral,
        local_diatonic=ca.local_diatonic,
        mode_signature=ca.mode_signature,
    )


def _serialize_bass_note(bn: BassNote, key: Key) -> BassNoteResponse:
    name = note_name_in_key(bn.pitch, key.scale_pitches, key.mode, key_root_name=key.root_name)
    return BassNoteResponse(
        pitch=bn.pitch,
        name=name,
        chord_symbol=bn.chord_symbol,
        position=bn.position,
        motion_from_previous=bn.motion_from_previous,
    )


def _serialize_chromatic_run(cr: ChromaticRun, key: Key) -> ChromaticRunResponse:
    notes = [note_name_in_key(n.pitch, key.scale_pitches, key.mode, key_root_name=key.root_name) for n in cr.notes]
    return ChromaticRunResponse(
        notes=notes,
        direction=cr.direction,
        start_position=cr.start_position,
        length=cr.length,
    )


# --- Routes ---


def _extract_pairs(format_a_text: str) -> list[ChordLyricPairResponse]:
    """Extract chord-lyric pairs from Format A text for the segmentation UI."""
    pairs: list[ChordLyricPairResponse] = []
    for line in format_a_text.split("\n"):
        line = line.strip()
        if not line:
            continue
        # Skip headers and metadata
        if line.startswith("[") or line.startswith("title:") or line.startswith("artist:") or line.startswith("key:") or line.startswith("mode:"):
            continue
        if "|" in line:
            parts = line.split("|", 1)
            pairs.append(ChordLyricPairResponse(
                chords=parts[0].strip(), lyrics=parts[1].strip(),
            ))
        else:
            pairs.append(ChordLyricPairResponse(chords=line, lyrics=""))
    return pairs


def _needs_segmentation(song_input) -> bool:
    """True if the song has no explicit sections and enough content to segment."""
    non_outro = [s for s in song_input.sections if s.name not in ("outro",)]
    if len(non_outro) != 1:
        return False
    # Only suggest if the single section has enough chords
    return len(non_outro[0].chords) > 8


@app.post("/api/detect-format", response_model=DetectFormatResponse)
def detect_format(req: DetectFormatRequest):
    """Detect input format and return preview without full analysis.

    This is lighter weight than full analysis - just detection + basic parsing.
    """
    from caspian.parsing.registry import FormatDetector, InputFormat

    try:
        # Detect format (or use hint)
        if req.format_hint:
            try:
                format_type = InputFormat(req.format_hint)
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid format hint: {req.format_hint}",
                )
        else:
            format_type = FormatDetector.detect(req.text)

        # Determine confidence based on format detection
        # High confidence for explicit formats, lower for fallbacks
        if format_type == InputFormat.UNKNOWN:
            confidence = "low"
        elif format_type in (InputFormat.FORMAT_A, InputFormat.UG_HTML, InputFormat.TAB4U_HTML):
            confidence = "high"
        elif format_type in (InputFormat.CHORDPRO, InputFormat.BAR_NOTATION):
            confidence = "high"
        else:  # WEBSITE_PASTE
            confidence = "medium"

        # Try to parse and extract preview
        registry = get_global_registry()
        try:
            song_input = registry.parse(req.text, format_hint=format_type)

            # Build preview
            sections = []
            for section in song_input.sections:
                first_chords = []
                if section.chords:
                    first_chords = [c.symbol for c in section.chords[:5]]
                elif section.bars:
                    # Extract chords from bars
                    for bar in section.bars[:3]:  # First 3 bars
                        if bar.content.chords:
                            for bc in bar.content.chords[:2]:  # First 2 chords per bar
                                first_chords.append(bc.symbol)
                                if len(first_chords) >= 5:
                                    break
                        if len(first_chords) >= 5:
                            break

                chord_count = len(section.chords) if section.chords else sum(
                    len(bar.content.chords) for bar in section.bars if bar.content.chords
                )

                sections.append(PreviewSection(
                    name=section.name,
                    chord_count=chord_count,
                    first_chords=first_chords,
                ))

            preview = FormatPreview(
                key=song_input.key or None,
                title=song_input.title or None,
                artist=song_input.artist or None,
                sections=sections,
            )

            return DetectFormatResponse(
                format=format_type.value,
                confidence=confidence,
                preview=preview,
            )

        except Exception as e:
            # Parse failed, return format detection with error
            return DetectFormatResponse(
                format=format_type.value,
                confidence="low",
                error=str(e),
            )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _song_chord_count(song_input: SongInput) -> int:
    return sum(len(s.chords) + sum(len(b.content.chords) for b in s.bars) for s in song_input.sections)


def _check_song_length(song_input: SongInput | None) -> None:
    if song_input is not None and _song_chord_count(song_input) > MAX_SONG_CHORDS:
        raise HTTPException(
            status_code=413,
            detail=f"This sheet has more than {MAX_SONG_CHORDS:,} chords. Paste one part of it at a time.",
        )


@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze(req: AnalyzeRequest):
    # Use registry for auto-detection and parsing
    registry = get_global_registry()
    no_chords = HTTPException(
        status_code=400,
        detail="We couldn't find any chords in this text. Paste a chord sheet: "
        "chords over lyrics, \"chords | lyrics\", ChordPro, or bar lines.",
    )
    staves = find_staves(req.text)
    try:
        song_input = registry.parse(req.text)
    except ValueError:
        song_input = None
    _check_song_length(song_input)
    chords_from_tab = False
    key_estimated = False
    if song_input is None or not any(s.chords or s.bars for s in song_input.sections):
        # A tab with no chord symbols: the chords its stacked notes make.
        from_tab = _song_from_tabs(staves, song_input)
        if from_tab is not None:
            _check_song_length(from_tab)
            song_input, chords_from_tab = from_tab, True
        else:
            # Single notes only (a riff or a melody): show and play the tab,
            # in the key its notes suggest, like a tab page from search.
            notes = [n.midi for st in staves for ev in st.events for n in ev.notes]
            if not notes:
                raise no_chords
            key = (song_input.key if song_input else "") or estimate_key(notes) or ""
            key_estimated = bool(key) and not (song_input and song_input.key)
            song_input = SongInput(
                title=song_input.title if song_input else "",
                artist=song_input.artist if song_input else "",
                key=key, sections=[],
            )
    else:
        # A paste with no blank lines between verses is one long section:
        # split it where the key changes, so the key change shows.
        song_input = split_at_key_changes(song_input)

    analysis = analyze_song(song_input)
    if not any(sec.chords for sec in analysis.sections) and not staves:
        raise no_chords  # nothing to show: an empty song page helps no one
    resp = _serialize_analysis(analysis)
    resp.chords_from_tab = chords_from_tab
    resp.key_estimated = key_estimated
    resp.capo = capo_from_text(req.text)  # "Capo 2" at the top, as on a fetched sheet
    summaries = [summarize_staff(st, analysis.key) for st in staves]
    if chords_from_tab and analysis.sections:
        melody_against_chords(summaries, analysis.sections[0], analysis.key)
    resp.tabs = [_serialize_tab(s) for s in summaries]

    if not chords_from_tab and _needs_segmentation(song_input):
        resp.segmentation_suggested = True
        resp.pairs = _extract_pairs(req.text)  # Use original text for pair extraction

    return resp


def _song_from_tabs(staves, parsed: SongInput | None) -> SongInput | None:
    """One section from the chords a tab's stacked notes make, in playing order."""
    chords: list[str] = []
    for staff in staves:
        for c in summarize_staff(staff, None).chords:
            if not chords or chords[-1] != c:
                chords.append(c)
    if not chords:
        return None
    return SongInput(
        title=parsed.title if parsed else "", artist=parsed.artist if parsed else "",
        key=parsed.key if parsed else "", key_mode=parsed.key_mode if parsed else "",
        sections=[SectionInput(name="tab", chords=[ChordInput(symbol=c) for c in chords])],
    )


def _section_tabs(raw, key) -> list[TabResponse]:
    """The tablature of a fetched sheet, each staff tagged with its section."""
    tabs: list[TabResponse] = []
    tuning = tuning_from_names(raw.tuning) if raw.tuning else None
    for i, section in enumerate(raw.sections):
        staves = find_staves("\n".join(section.tabs), tuning)
        anchors = section.tab_anchors if len(section.tab_anchors) == len(staves) else []
        for n, staff in enumerate(staves):
            tab = _serialize_tab(summarize_staff(staff, key))
            tab.section = i
            if anchors:
                tab.line = _lines_before(section, anchors[n])
            tabs.append(tab)
    return tabs


def _lines_before(section, raw_count: int) -> int | None:
    """How many of the section's chord/lyric lines come before a staff, as the
    converter counts them (a chord row and the words under it are one line)."""
    from caspian.sources.converter import _detect_bar_lines, _parse_legacy_chords
    from caspian.parsing.rtl_handler import detect_section_type
    if _detect_bar_lines(section.lines):
        return None   # bar-line sections are read as bars, not lines
    _, lines = _parse_legacy_chords(section.lines[:raw_count], detect_section_type(section.name), False)
    return len(lines)


def _serialize_tab(summary) -> TabResponse:
    return TabResponse(
        tuning=summary.tuning, bars=summary.bars, repeat=summary.repeat,
        events=[TabEventResponse(**ev.__dict__) for ev in summary.events],
        chords=summary.chords,
        lines=summary.lines,
        melody_fit=MelodyFitResponse(**summary.melody_fit.__dict__) if summary.melody_fit else None,
    )


@app.post("/api/analyze-section", response_model=SectionResponse)
def analyze_section_endpoint(req: AnalyzeSectionRequest):
    key = Key.from_name(req.key_root_name, req.key_mode)
    chords = []
    for symbol in req.chord_symbols:
        try:
            chords.append(parse_chord(symbol))
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid chord symbol: {symbol}",
            )
    section = SectionInput(
        name=req.section_name,
        chords=[ChordInput(symbol=c.symbol) for c in chords],
    )
    section_analysis = analyze_section(section, key)
    return _serialize_section(section_analysis, key)


class ArchiveRhythmRequest(BaseModel):
    title: str
    staves: list[dict]


@app.post("/api/archive-rhythm")
def archive_rhythm_endpoint(req: ArchiveRhythmRequest):
    """Note lengths for a pasted tab from a near-identical Guitar Pro transcription. 404 while switched off."""
    from caspian.analysis import archive_rhythm
    if not archive_rhythm.enabled():
        raise HTTPException(status_code=404, detail="Not available")
    return {"rhythm": archive_rhythm.find_rhythm(req.title, req.staves)}


@app.get("/api/chord-completions")
def chord_completions_endpoint(
    prefix: str,
    key_root_name: str,
    key_mode: str,
    prev_chord: str | None = None,
    next_chord: str | None = None,
    limit: int = 30,
):
    """Return chord symbols matching prefix, ordered by musical anticipation."""
    try:
        completions = chord_completions(
            prefix=prefix,
            key_root_name=key_root_name,
            key_mode=key_mode,
            prev_chord_symbol=prev_chord,
            next_chord_symbol=next_chord,
            limit=limit,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"completions": completions}


@app.get("/api/chord-substitutions")
def chord_substitutions_endpoint(
    chord: str = Query(..., description="Chord symbol to find substitutions for"),
    key_root_name: str = Query(...),
    key_mode: str = Query(...),
    prev_chord: str | None = Query(default=None),
    next_chord: str | None = Query(default=None),
    limit: int = Query(default=10, ge=1, le=50),
):
    """Return suggested chord substitutions ordered by confidence and voice leading distance."""
    try:
        subs = suggest_substitutions(chord, key_root_name, key_mode, prev_chord, next_chord, limit)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"chord": chord, "substitutions": [s.model_dump() for s in subs]}


logger = logging.getLogger(__name__)


class FreeNarrativeQuota:
    """Narratives per visitor per day on the free models.

    Groq's free gpt-oss-120b allows 1,000 requests a day for the whole app, so
    one visitor shouldn't spend it all. ponytail: in-memory, per machine.
    """

    def __init__(self, per_day: int):
        self.per_day = per_day
        self.used: dict[str, list[datetime]] = {}

    def take(self, who: str) -> bool:
        now = datetime.now()
        recent = [t for t in self.used.get(who, []) if now - t < timedelta(days=1)]
        if len(recent) >= self.per_day:
            self.used[who] = recent
            return False
        self.used[who] = [*recent, now]
        return True

    def give_back(self, who: str) -> None:
        """Undo a take() whose narrative failed, so errors don't eat the day's quota."""
        if self.used.get(who):
            self.used[who].pop()


_free_narratives = FreeNarrativeQuota(int(os.environ.get("CASPIAN_FREE_LLM_DAILY", "5")))


class LlmStatusResponse(BaseModel):
    free_available: bool
    free_per_day: int


@app.get("/api/llm-status", response_model=LlmStatusResponse)
def llm_status():
    """Whether the AI narrative works without the visitor's own key."""
    return LlmStatusResponse(
        free_available=bool(get_free_llm_providers()),
        free_per_day=_free_narratives.per_day,
    )


@app.post("/api/llm-analyze", response_model=LlmAnalyzeResponse)
async def llm_analyze(
    req: AnalyzeResponse,
    request: Request,
    x_anthropic_api_key: str | None = Header(default=None),
    x_openai_api_key: str | None = Header(default=None),
    current_user: dict | None = Depends(get_current_user),
):
    # Resolve user-supplied key; Anthropic takes priority over OpenAI
    user_api_key: str | None = None
    user_provider: str | None = None
    use_free = False
    who = ""
    if x_anthropic_api_key:
        user_api_key = x_anthropic_api_key
        user_provider = "claude"
    elif x_openai_api_key:
        user_api_key = x_openai_api_key
        user_provider = "openai"
    elif not await _is_pro(current_user):
        # The server's paid key is for Pro accounts only; everyone else gets
        # the free models, a few times a day.
        if not get_free_llm_providers():
            raise HTTPException(
                status_code=403,
                detail="Song narratives need a Pro account or your own Anthropic or OpenAI key in Settings.",
            )
        who = _client_ip(request)
        if not _free_narratives.take(who):
            raise HTTPException(
                status_code=429,
                detail=f"You've used today's {_free_narratives.per_day} free narratives. "
                "Try again tomorrow, or add your own Anthropic or OpenAI key in Settings.",
            )
        use_free = True

    try:
        raw = await generate_llm_analysis(
            req.model_dump(),
            user_api_key=user_api_key,
            user_provider=user_provider,
            use_free=use_free,
        )
    except LLMNotConfiguredError:
        if use_free:
            _free_narratives.give_back(who)
        raise HTTPException(
            status_code=503,
            detail="No API key configured. Enter your Anthropic or OpenAI key in settings.",
        )
    except LLMBusyError as exc:
        if use_free:
            _free_narratives.give_back(who)
        logger.warning("LLM analysis rate limited", exc_info=True)
        # The provider's message names our account and its billing page: the
        # visitor gets a code the page words in their language, plus which
        # limit ran out (TPM/TPD...) and the wait, so a busy day can be told
        # from a busy minute without the server logs.
        raise HTTPException(
            status_code=503,
            detail={"code": "llm_busy", "limit": exc.limit, "retry_in": exc.retry_in},
        )
    except RuntimeError as exc:
        if use_free:
            _free_narratives.give_back(who)
        logger.exception("LLM analysis failed")
        if use_free:
            raise HTTPException(status_code=502, detail={"code": "llm_failed"}) from exc
        # The visitor's own key: its error (bad key, no credit) is theirs to read.
        raise HTTPException(status_code=502, detail=str(exc))
    if use_free and raw.get("cached"):
        # A cached write-up cost no model tokens: it doesn't use up the day's free ones.
        _free_narratives.give_back(who)
    sections = [
        LlmSectionNarrative(name=s["name"], narrative=s["narrative"])
        for s in raw.get("sections", [])
    ]
    return LlmAnalyzeResponse(
        sections=sections,
        overall_summary=raw.get("overall_summary", ""),
        model=raw.get("model"),
        cached=bool(raw.get("cached")),
    )


# --- Uberchord API proxy ---

_uberchord_cache: dict[str, list] = {}


@app.get("/api/uberchord/{chord_name:path}")
async def uberchord_proxy(chord_name: str):
    """Proxy requests to the Uberchord API to avoid CORS issues."""
    if len(chord_name) > 32:
        raise HTTPException(status_code=400, detail="Not a chord name")
    if chord_name in _uberchord_cache:
        return _uberchord_cache[chord_name]

    encoded = urllib.parse.quote(chord_name, safe="")
    url = f"https://api.uberchord.com/v1/chords/{encoded}"

    def _fetch():
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                return _json.loads(resp.read())
        except Exception:
            return []

    data = await asyncio.to_thread(_fetch)
    if len(_uberchord_cache) >= 2000:
        _uberchord_cache.pop(next(iter(_uberchord_cache)))
    _uberchord_cache[chord_name] = data
    return data


# --- Cache Management API ---

# --- Search & Fetch endpoints ---


# Longest wait for Tab4u when the query is in English letters (seconds).
# Hebrew queries took 0.6-0.9 s live; a stuck Tab4u search took 19.6 s.
LATIN_TAB4U_TIMEOUT = 4.0
# Results read from one Tab4u search page (it is one request either way).
TAB4U_RESULTS = 50
# After a site fails a search, it is left alone this long (seconds); searches
# meanwhile use the cache and the other site. Live, 13 Dec 2026 ~23:35-23:46 UTC:
# every new Ultimate Guitar search from the server came back empty for about
# ten minutes after heavy test runs, and each search still sent up to a dozen
# requests to UG (title guesses, Hebrew spellings), which can only prolong a block.
SITE_REST_SECONDS = 60.0
_site_resting_until: dict[str, float] = {}


def site_is_resting(site: str) -> bool:
    return time.monotonic() < _site_resting_until.get(site, 0.0)


@app.get("/api/search-songs", response_model=SearchSongsResponse)
async def search_songs(
    q: str = Query(..., description="Search query", min_length=1, max_length=200),
    source: str = Query("all", description="Source: all, ug, or tab4u", pattern="^(all|ug|tab4u)$"),
    limit: int = Query(10, description="Max results", ge=1, le=50),
    response: Response = None,
) -> SearchSongsResponse:
    """Search for chord sheets across sources."""
    results: list[SearchResult] = []
    # Seconds spent waiting on each site (and the spelling model), sent back as
    # a Server-Timing header so slow searches can be measured on the live site.
    waited: dict[str, float] = {}

    def note(name: str, started: float) -> None:
        waited[name] = max(waited.get(name, 0.0), time.monotonic() - started)

    unavailable: set[str] = set()

    async def from_site(site: str, make, text: str, n: int,
                        timeout: float | None = None) -> list[SearchResult]:
        kept = search_cache.get(site, f"{n}:{text}")
        # An empty answer is asked again: one kept while a site was failing
        # would hide its songs for the cache's whole lifetime.
        if kept:
            return [SearchResult(**r) for r in kept]
        if site_is_resting(site):
            unavailable.add(site)
            return []
        src = make()
        started = time.monotonic()
        try:
            found = await asyncio.wait_for(src.search(text, limit=n), timeout)
        except asyncio.TimeoutError:
            # Not cached: the next search asks the site again.
            logger.warning(f"{site} search gave up after {timeout}s: {text!r}")
            return []
        except Exception as e:
            logger.warning(f"{site} search failed, resting it {SITE_REST_SECONDS:.0f}s: {e}")
            _site_resting_until[site] = time.monotonic() + SITE_REST_SECONDS
            unavailable.add(site)
            return []
        finally:
            note(site, started)
            await src.client.aclose()
        if found:
            # Kept even when one of UG's search kinds failed: live (14 Dec 2026
            # ~00:25 UTC) UG answered some kinds and not others for every
            # search, and asking again each time only adds to its load.
            search_cache.set(site, f"{n}:{text}", [r.model_dump() for r in found])
        elif getattr(src, "partial", False):
            unavailable.add(site)
        return found

    # A query typed in English letters is mostly answered by UG; Tab4u is asked
    # too in case it is a Hebrew title, but it must not hold the answer back:
    # "so what miles davis" waited 19.6 s for Tab4u while UG took 0.23 s (live,
    # 13 Dec 2026). Hebrew queries need Tab4u, so they still wait for it.
    tab4u_timeout = LATIN_TAB4U_TIMEOUT if is_latin_query(q) and source == "all" else None

    async def ask(text: str, tab4u: bool = True) -> list[SearchResult]:
        # Both sites at once: one after the other, a search waited for UG and
        # then for Tab4u (seconds from Fly), every time.
        jobs = []
        if source in ["all", "ug"]:
            # Ask for every version: the ranking below picks the best and keeps the rest.
            jobs.append(from_site("ug", UltimateGuitarSource, text, 50))
        if source in ["all", "tab4u"] and tab4u:
            # Every result on Tab4u's page, not just the first `limit`: the page
            # is fetched anyway, and a short common word (רק) fills it with loose
            # matches (442 for "רק בשבילו" on tab4u.com, 13 Dec 2026). The ranking below trims to `limit`.
            jobs.append(from_site("tab4u", Tab4uSource, text, TAB4U_RESULTS, tab4u_timeout))
        return [r for found in await asyncio.gather(*jobs) for r in found]

    async def hebrew_spellings(text: str) -> tuple[list[str], list[SearchResult]]:
        wanted = song_query(text)
        # The letter-by-letter spelling needs no model: search it while the model thinks.
        plain = to_hebrew(wanted)
        plain_search = asyncio.ensure_future(ask(plain)) if plain else None
        try:
            started = time.monotonic()
            guessed = await model_spellings(wanted)
            note("spelling", started)
            spellings = [s for s in dict.fromkeys([*guessed, plain]) if s]
            answers = await asyncio.gather(*(ask(s) for s in spellings if s != plain))
            if plain_search is not None:
                answers.append(await plain_search)
        except asyncio.CancelledError:
            if plain_search is not None:
                plain_search.cancel()
            raise
        return spellings, [r for a in answers for r in a]

    # "free bird solo", "hotel california tab": words beyond the song's name ask for a tab.
    wants_tab = bool({w.casefold() for w in q.split()} - {w.casefold() for w in song_query(q).split()}
                     - {"chords", "chord"})

    def answers(r: SearchResult) -> bool:
        # Whether a result can answer the query by itself. A Guitar Pro file is
        # only a link on a song's card, and with no card it is not listed: "Chão
        # de Giz Zé Ramalho" found UG's Guitar Pro file, skipped the title-only
        # search and listed nothing relevant (live sweep 13 Dec 2026). A tab
        # page with no chords answers only a query that asked for a tab: "hine
        # ma tov" matched UG's tab page and never searched Tab4u's Hebrew chords.
        return r.kind != "gp" and (r.kind != "tab" or wants_tab)

    try:
        searched_as: list[str] = []
        if is_latin_query(q):
            # It may be a Hebrew title typed in English letters ("ein li eretz
            # acheret"); the sites list those songs in Hebrew. The Hebrew
            # spellings are searched at the same time as the query, since each
            # Tab4u search takes seconds from Fly, and used only when no title
            # is what was typed: "ahava rishona" matched אהבה ממבט ראשון
            # loosely and missed אהבה ראשונה (live, 13 Dec 2026).
            hebrew_search = asyncio.ensure_future(hebrew_spellings(q))
            results = await ask(q)
            if any(match_score(q, r) == 2 for r in results if answers(r)):
                # The typed title was found: don't wait for the Hebrew spellings.
                hebrew_search.cancel()
            else:
                spellings, hebrew = await hebrew_search
                searched_as = spellings
                results.extend(hebrew)
                # Two spellings can find the same page: keep it once.
                seen: set[str] = set()
                results = [r for r in results if not (r.url in seen or seen.add(r.url))]
        else:
            results = await ask(q)

        if not any(match_score(q, r) >= 1 for r in results if answers(r)):
            # The sites search titles, so a song typed with its artist can
            # find nothing ("So What Miles Davis" gave David Guetta songs; "So
            # What" alone finds it, live 13 Dec 2026). Try the query without
            # its last or first words, which is where the artist usually is;
            # the ranking below still wants every typed word in the title or
            # artist.
            parts = title_guesses(q)
            if parts:
                # Tab4u takes seconds per search from Fly and lists Israeli
                # songs by Hebrew titles, so Latin guesses go to UG only
                # (unless Tab4u is the only site asked).
                tab4u = not is_latin_query(q) or source == "tab4u"
                more = await asyncio.gather(*(ask(p, tab4u) for p in parts))
                seen = {r.url for r in results}
                results = results + [r for a in more for r in a if not (r.url in seen or seen.add(r.url))]

        results = rank_results(q, results, limit, tuple(searched_as))
        if response is not None and waited:
            response.headers["Server-Timing"] = ", ".join(
                f"{name};dur={secs * 1000:.0f}" for name, secs in waited.items())

        return SearchSongsResponse(
            query=q,
            source=source,
            results=results,
            total=len(results),
            searched_as=searched_as,
            unavailable=sorted(unavailable),
        )
    except Exception as e:
        logger.error(f"Search failed: {e}")
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")


def _sections_chords(song: SongInput) -> list:
    """Each section's chords, parsed."""
    out = []
    for section in song.sections:
        symbols = [c.symbol for c in section.chords] + [
            bc.symbol for bar in section.bars for bc in bar.content.chords]
        chords = []
        for sym in symbols:
            try:
                chords.append(parse_chord(sym))
            except ValueError:
                continue
        out.append(chords)
    return out


def _section_ends(song: SongInput) -> list:
    """The last chord of each section, where the music comes to rest."""
    ends = []
    for section in song.sections:
        symbols = [c.symbol for c in section.chords] + [
            bc.symbol for bar in section.bars for bc in bar.content.chords]
        for sym in reversed(symbols):
            try:
                ends.append(parse_chord(sym))
                break
            except ValueError:
                continue
    return ends


def _all_chords(song: SongInput) -> list:
    chords = []
    for section in song.sections:
        symbols = [c.symbol for c in section.chords] + [
            bc.symbol for bar in section.bars for bc in bar.content.chords]
        for sym in symbols:
            try:
                chords.append(parse_chord(sym))
            except ValueError:
                continue
    return chords


def _open_sheet(raw, url: str, site: str) -> FetchSheetResponse:
    """Analyze a chord sheet read from a site page (fetched, or sent by the user's browser)."""
    # The text a user edits says only what the page says (no guessed key).
    input_text = raw_to_editable_text(raw)
    key_estimated = False
    if not raw.key and not any(s.lines for s in raw.sections):
        # A tab page with no chords and no stated key: guess the key from its notes.
        tuning = tuning_from_names(raw.tuning) if raw.tuning else None
        notes = [n.midi for s in raw.sections for staff in find_staves("\n".join(s.tabs), tuning)
                 for ev in staff.events for n in ev.notes]
        guess = estimate_key(notes)
        if guess:
            raw = raw.model_copy(update={"key": guess})
            key_estimated = True

    try:
        song_input = convert_raw_to_song_input(raw)
        if song_input.key and not stated_key_is_plausible(
                _all_chords(song_input), song_input.key, _section_ends(song_input),
                _sections_chords(song_input)):
            # The site's key disagrees with its own chords: find it from them.
            song_input = song_input.model_copy(update={"key": "", "key_mode": ""})
    except Exception as e:
        logger.error(f"Conversion failed for URL {url}: {e}")
        raise HTTPException(status_code=422, detail="We couldn't read the chords on this page. Try another version from the list.")
    _check_song_length(song_input)

    try:
        analysis = analyze_song(song_input)
        analysis_response = _serialize_analysis(analysis)
        analysis_response.tabs = _section_tabs(raw, analysis.key)
        analysis_response.key_estimated = key_estimated
        analysis_response.capo = raw.capo or capo_from_text(raw.raw_text or "")
    except Exception as e:
        logger.error(f"Analysis failed for URL {url}: {e}")
        raise HTTPException(status_code=500, detail="We couldn't analyze this page.")

    if not any(sec.chords for sec in analysis.sections) and not analysis_response.tabs:
        # e.g. a Tab4u page marked "ללא אקורדים": the words only. Analyzing it
        # would open an empty song page, so say what is missing instead.
        raise HTTPException(
            status_code=422,
            detail=f"{site} has no chords for this song, only the words. "
            "Try another version from the list, or paste the chords.",
        )

    return FetchSheetResponse(
        source_url=url,
        fetched_at=datetime.now().isoformat(),
        analysis=analysis_response,
        input_text=input_text,
    )


@app.get("/api/fetch-sheet", response_model=FetchSheetResponse)
async def fetch_sheet(
    url: str = Query(..., description="URL to the chord sheet"),
) -> FetchSheetResponse:
    """Fetch a chord sheet from external source and analyze it."""
    try:
        # The site is read from the URL's host, never from a substring: "tab4u"
        # anywhere in the URL used to let any address through (SSRF, 2026-12-14).
        allowed = site_of(url)
        if allowed == ULTIMATE_GUITAR:
            source, source_key, site = UltimateGuitarSource(), "ultimate_guitar", "Ultimate Guitar"
        elif allowed == TAB4U:
            source, source_key, site = Tab4uSource(), "tab4u", "Tab4u"
        else:
            raise HTTPException(
                status_code=400,
                detail="Unsupported source. Only Ultimate Guitar and Tab4u are supported.",
            )

        # A song that opened once keeps opening, even when the site blocks us later.
        raw = cache.get(url, source_key)
        if raw is None:
            try:
                try:
                    raw = await source.fetch(url)
                except ValueError:
                    raise
                except Exception as e:
                    # A slow or dropped answer is often fine the second time
                    # (Tab4u 502 on עזבי את חיי, then 200: live, 13 Dec 2026).
                    logger.warning(f"Fetch failed for URL {url}, trying again: {e}")
                    raw = await source.fetch(url)
            except ValueError as e:  # the sources raise ValueError for 404 / unreadable pages
                logger.warning(f"Fetch failed for URL {url}: {e}")
                raise HTTPException(status_code=404, detail=f"{site} no longer has this song page.")
            except Exception as e:
                logger.warning(f"Fetch failed for URL {url}: {e}")
                raise HTTPException(
                    status_code=502,
                    detail=f"{site} isn't letting us open this song right now. "
                    "Try another version from the list, or paste the chords.",
                )
            finally:
                await source.client.aclose()
            cache.set(url, source_key, raw, ttl_hours=24 * 30)
        elif source_key == "ultimate_guitar" and raw.raw_text:
            # Read a cached page again with today's reader (it keeps the page text),
            # so pages cached before a reader fix (tablature, 2026-12) get it too.
            raw.sections = read_ug_content(raw.raw_text)

        return _open_sheet(raw, url, site)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error fetching sheet from {url}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


# --- Send to Caspian ---
# The user opens a song page on a chord site in their own browser and taps the
# "Send to Caspian" bookmark: it posts the page's song (read from the page the
# browser already shows) here, and opens Caspian on it. Caspian never fetches
# the page itself in this flow: Ultimate Guitar refuses our server
# (https://www.ultimate-guitar.com/about/tos.htm, 5.4-5.5). Sent pages are kept
# in memory for a short while only, never in the shared cache, since anyone can
# send anything for any address.

_SEND_TTL_SECONDS = 30 * 60
_SEND_MAX_BYTES = 300_000
_SEND_MAX_KEPT = 50
_sent_pages: dict[str, tuple[float, dict]] = {}


def _keep_sent(payload: dict) -> str:
    import secrets
    now = time.time()
    for k in [k for k, (t, _) in _sent_pages.items() if now - t > _SEND_TTL_SECONDS]:
        _sent_pages.pop(k, None)
    while len(_sent_pages) >= _SEND_MAX_KEPT:
        _sent_pages.pop(next(iter(_sent_pages)))
    key = secrets.token_urlsafe(16)
    _sent_pages[key] = (now, payload)
    return key


def _host(url: str) -> str:
    try:
        return (urllib.parse.urlparse(url).hostname or "").lower()
    except ValueError:
        return ""


def _is_site(url: str, domain: str) -> bool:
    host = _host(url)
    return host == domain or host.endswith("." + domain)


class SentPageResponse(BaseModel):
    source_url: str
    site: str
    # A song page Caspian could read: the analysis and the sheet as editable text.
    analysis: AnalyzeResponse | None = None
    input_text: str = ""


@app.post("/api/send")
async def send_page(request: Request):
    """Take a song page sent from the user's browser and open Caspian on it."""
    from fastapi.responses import RedirectResponse
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > _SEND_MAX_BYTES:
            raise HTTPException(status_code=413, detail="This page is too big to send.")
    # The bookmark sends a form: payload=<the page's song as JSON>.
    raw = (urllib.parse.parse_qs(body.decode("utf-8", "replace")).get("payload") or [None])[0]
    try:
        payload = _json.loads(raw) if isinstance(raw, str) else None
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Nothing was sent.")
    key = _keep_sent(payload)
    return RedirectResponse(f"/#send={key}", status_code=303)


@app.get("/api/send")
async def send_page_without_song():
    """/api/send opened without a song (e.g. a browser that dropped the POST): show how to send one."""
    from fastapi.responses import RedirectResponse
    return RedirectResponse("/#send-to-caspian", status_code=303)


@app.get("/api/send/{key}", response_model=SentPageResponse)
async def get_sent_page(key: str) -> SentPageResponse:
    """The analysis of a page sent with "Send to Caspian"."""
    kept = _sent_pages.get(key)
    if not kept or time.time() - kept[0] > _SEND_TTL_SECONDS:
        raise HTTPException(status_code=404, detail="This sent page has expired. Send it again from the song page.")
    payload = kept[1]
    url = str(payload.get("url") or "")[:2000]
    site = str(payload.get("site") or "")
    try:
        if site == "ug" and _is_site(url, "ultimate-guitar.com") and isinstance(payload.get("data"), dict):
            from caspian.sources.ultimate_guitar import parse_tab_data
            try:
                raw = parse_tab_data(payload["data"], url)
            except (KeyError, TypeError, ValueError) as e:
                logger.warning(f"Sent UG page unreadable ({url}): {e}")
                raise HTTPException(status_code=422, detail="We couldn't read the chords on this page.")
            sheet = _open_sheet(raw, url, "Ultimate Guitar")
            return SentPageResponse(source_url=url, site="Ultimate Guitar",
                                    analysis=sheet.analysis, input_text=sheet.input_text)
        if site == "tab4u" and _is_site(url, "tab4u.com") and isinstance(payload.get("html"), str):
            from caspian.sources.tab4u import parse_song_page
            try:
                raw = parse_song_page(payload["html"], url)
            except ValueError as e:
                logger.warning(f"Sent Tab4u page unreadable ({url}): {e}")
                raise HTTPException(status_code=422, detail="We couldn't read the chords on this page.")
            sheet = _open_sheet(raw, url, "Tab4u")
            return SentPageResponse(source_url=url, site="Tab4u",
                                    analysis=sheet.analysis, input_text=sheet.input_text)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Sent page failed ({url}): {e}")
        raise HTTPException(status_code=500, detail="Internal server error")
    # Any other page: its text, read in the browser like a paste.
    text = payload.get("text")
    if not isinstance(text, str) or not text.strip():
        raise HTTPException(status_code=422, detail="No chords were found on that page. Select the chords on the page and send again.")
    return SentPageResponse(source_url=url, site=_host(url), input_text=text[:200_000])


# --- Auth endpoints ---


class RegisterRequest(BaseModel):
    email: str
    password: str
    display_name: str = ""


class LoginRequest(BaseModel):
    email: str
    password: str


class AuthResponse(BaseModel):
    token: str
    user: dict


class UserResponse(BaseModel):
    id: str
    email: str
    display_name: str
    tier: str
    created_at: str


@app.post("/api/auth/register", response_model=AuthResponse, status_code=201)
async def register(req: RegisterRequest):
    """Register a new user account."""
    # The sign-up form asks for 6+ characters; bcrypt reads at most 72 bytes and
    # bcrypt 5 raises on more (a 500 before this check).
    if not 6 <= len(req.password) or len(req.password.encode()) > 72:
        raise HTTPException(status_code=400, detail="Password must be 6 to 72 characters.")
    if len(req.email) > 254 or "@" not in req.email or len(req.display_name) > 100:
        raise HTTPException(status_code=400, detail="Check the email and name.")
    _check_disk_room()
    try:
        user = await auth_register(
            email=req.email,
            password=req.password,
            display_name=req.display_name,
            repo=user_repo,
        )
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))

    from caspian.auth.service import create_token
    token = create_token(user.id, user.email, user.tier)
    return AuthResponse(
        token=token,
        user={
            "id": user.id,
            "email": user.email,
            "display_name": user.display_name,
            "tier": user.tier,
            "created_at": user.created_at,
        },
    )


@app.post("/api/auth/login", response_model=AuthResponse)
async def login(req: LoginRequest):
    """Login with email and password."""
    if len(req.password.encode()) > 72 or len(req.email) > 254:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    try:
        user, token = await auth_login(
            email=req.email,
            password=req.password,
            repo=user_repo,
        )
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    return AuthResponse(
        token=token,
        user={
            "id": user.id,
            "email": user.email,
            "display_name": user.display_name,
            "tier": user.tier,
            "created_at": user.created_at,
        },
    )


@app.get("/api/auth/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    """Get the current authenticated user's profile."""
    if current_user is None:
        raise HTTPException(status_code=401, detail="Authentication required")

    user = await user_repo.get(current_user["user_id"])
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    return UserResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        tier=user.tier,
        created_at=user.created_at,
    )


async def _is_pro(current_user: dict | None) -> bool:
    """Pro, as the stored account says: never the token's own "tier" claim, so a
    token signed with a leaked secret can't spend the server's paid AI keys."""
    if not current_user:
        return False
    try:
        user = await user_repo.get(str(current_user.get("user_id") or current_user.get("id") or ""))
    except BadIdError:
        return False
    return bool(user and user.tier == "pro")


def _resolve_user_id(current_user: dict | None) -> str:
    """The signed-in user's id. Signed-out visitors keep songs in their browser;
    the server never trusts a client-chosen id (everyone used to share 'local')."""
    if current_user is None:
        raise HTTPException(status_code=401, detail="Sign in to keep songs in your cloud library.")
    return current_user["user_id"]


# --- Sheet Scanning ---


@app.post("/api/scan-sheet")
async def scan_sheet(
    request: Request,
    current_user: dict | None = Depends(get_current_user),
):
    """Scan a music sheet image and extract chord information.

    Accepts multipart/form-data with a 'file' field containing the image.
    Pro users can use the server's API key; others must provide their own.
    """
    # Pro accounts use the server's key (api_key=None); everyone else brings their own.
    api_key = request.headers.get("x-anthropic-api-key") or None
    if not api_key and not await _is_pro(current_user):
        raise HTTPException(
            status_code=403,
            detail="Sheet scanning needs a Pro account or your own Anthropic key in Settings.",
        )

    async with _scan_slots:
        return await _scan(request, api_key)


# Two scans at a time: each holds a photo of up to 10 MB (and its base64 copy).
_scan_slots = asyncio.Semaphore(2)


async def _scan(request: Request, api_key: str | None):
    # Parse multipart form data
    form = await request.form()
    file = form.get("file")
    if not file:
        raise HTTPException(status_code=400, detail="No file uploaded")

    # Read file content
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:  # 10MB limit
        raise HTTPException(status_code=400, detail="File too large (max 10MB)")

    # Determine media type
    content_type = getattr(file, "content_type", "image/jpeg") or "image/jpeg"
    if content_type not in ("image/jpeg", "image/png", "image/gif", "image/webp"):
        raise HTTPException(status_code=400, detail=f"Unsupported image type: {content_type}")

    try:
        scan_result = await scan_sheet_image(content, media_type=content_type, api_key=api_key)
    except SheetScanError as e:
        raise HTTPException(status_code=502, detail=str(e))

    # Convert to input text
    input_text = scan_result_to_input_text(scan_result)

    return {
        "scan_result": scan_result,
        "input_text": input_text,
    }


# --- Song CRUD endpoints ---


class SaveSongRequest(BaseModel):
    """Request body for creating/updating a song."""

    title: str = Field(default="", max_length=300)
    artist: str = Field(default="", max_length=300)
    key_root: str = Field(default="", max_length=10)
    key_mode: str = Field(default="", max_length=30)
    input_text: str = Field(default="", max_length=MAX_TEXT)
    metadata: dict = {}
    analysis_metadata: dict | None = None


class SongDocumentResponse(BaseModel):
    id: str
    user_id: str
    title: str
    artist: str
    key_root: str
    key_mode: str
    input_text: str
    created_at: str
    updated_at: str
    last_opened_at: str
    metadata: dict
    analysis_metadata: dict | None


def _song_to_response(song: SongDocument) -> SongDocumentResponse:
    return SongDocumentResponse(
        id=song.id,
        user_id=song.user_id,
        title=song.title,
        artist=song.artist,
        key_root=song.key_root,
        key_mode=song.key_mode,
        input_text=song.input_text,
        created_at=song.created_at,
        updated_at=song.updated_at,
        last_opened_at=song.last_opened_at,
        metadata=song.metadata.model_dump(),
        analysis_metadata=song.analysis_metadata.model_dump() if song.analysis_metadata else None,
    )


# Songs one account can keep, and free space kept on the volume. Sign-up needs
# no email check, so without these one script could fill the volume that holds
# everyone's accounts and songs (security audit, 15 Dec 2026).
MAX_SONGS_PER_USER = 2000
MIN_FREE_BYTES = 100 * 1024 * 1024


def _check_disk_room() -> None:
    import shutil
    try:
        free = shutil.disk_usage(".data" if Path(".data").exists() else ".").free
    except OSError:
        return
    if free < MIN_FREE_BYTES:
        logger.error("Volume almost full: %s bytes free; refusing new writes", free)
        raise HTTPException(status_code=507, detail="Caspian's storage is full right now. Try again later.")


@app.get("/api/songs", response_model=list[SongDocumentResponse])
async def list_songs(
    q: str | None = Query(default=None, description="Search query"),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: dict | None = Depends(get_current_user),
):
    """List saved songs for a user."""
    uid = _resolve_user_id(current_user)
    songs = await song_repo.list(user_id=uid, query=q, limit=limit)
    return [_song_to_response(s) for s in songs]


@app.post("/api/songs", response_model=SongDocumentResponse, status_code=201)
async def create_song(
    req: SaveSongRequest,
    current_user: dict | None = Depends(get_current_user),
):
    """Save a new song."""
    from caspian.db.models import SongMetadata, AnalysisMetadata

    uid = _resolve_user_id(current_user)
    _check_disk_room()
    if await song_repo.count(uid) >= MAX_SONGS_PER_USER:
        raise HTTPException(status_code=409, detail=f"Your library holds {MAX_SONGS_PER_USER:,} songs. Delete some to save more.")
    song = SongDocument(
        id=song_repo.generate_id(),
        user_id=uid,
        title=req.title,
        artist=req.artist,
        key_root=req.key_root,
        key_mode=req.key_mode,
        input_text=req.input_text,
        metadata=SongMetadata(**req.metadata) if req.metadata else SongMetadata(),
        analysis_metadata=AnalysisMetadata(**req.analysis_metadata) if req.analysis_metadata else None,
    )
    saved = await song_repo.save(song)
    return _song_to_response(saved)


@app.get("/api/songs/{song_id}", response_model=SongDocumentResponse)
async def get_song(
    song_id: str,
    current_user: dict | None = Depends(get_current_user),
):
    """Get a single song by ID."""
    uid = _resolve_user_id(current_user)
    song = await song_repo.get(song_id, user_id=uid)
    if not song:
        raise HTTPException(status_code=404, detail="Song not found")
    return _song_to_response(song)


@app.put("/api/songs/{song_id}", response_model=SongDocumentResponse)
async def update_song(
    song_id: str,
    req: SaveSongRequest,
    current_user: dict | None = Depends(get_current_user),
):
    """Update an existing song (full replace)."""
    from caspian.db.models import SongMetadata, AnalysisMetadata

    uid = _resolve_user_id(current_user)
    existing = await song_repo.get(song_id, user_id=uid)
    if not existing:
        raise HTTPException(status_code=404, detail="Song not found")
    _check_disk_room()

    updated = existing.model_copy(update={
        "title": req.title,
        "artist": req.artist,
        "key_root": req.key_root,
        "key_mode": req.key_mode,
        "input_text": req.input_text,
        "metadata": SongMetadata(**req.metadata) if req.metadata else existing.metadata,
        "analysis_metadata": AnalysisMetadata(**req.analysis_metadata) if req.analysis_metadata else existing.analysis_metadata,
    })
    saved = await song_repo.save(updated)
    return _song_to_response(saved)


@app.post("/api/songs/{song_id}/touch")
async def touch_song(
    song_id: str,
    current_user: dict | None = Depends(get_current_user),
):
    """Update a song's last_opened_at timestamp."""
    from datetime import datetime, timezone

    uid = _resolve_user_id(current_user)
    song = await song_repo.get(song_id, user_id=uid)
    if not song:
        raise HTTPException(status_code=404, detail="Song not found")

    updated = song.model_copy(update={
        "last_opened_at": datetime.now(timezone.utc).isoformat(),
    })
    await song_repo.save(updated)
    return {"ok": True}


@app.delete("/api/songs/{song_id}")
async def delete_song(
    song_id: str,
    current_user: dict | None = Depends(get_current_user),
):
    """Delete a song."""
    uid = _resolve_user_id(current_user)
    deleted = await song_repo.delete(song_id, user_id=uid)
    if not deleted:
        raise HTTPException(status_code=404, detail="Song not found")
    return {"ok": True}


def spa_file(dist: Path, path: str) -> Path | None:
    """The built file a URL path names, or None. Only files inside the build: "%2e%2e%2f" in a URL
    arrives as "../", and without this check any file on the machine was served, the Fly volume and
    /proc included (found 2026-12-14)."""
    root = dist.resolve()
    file = (root / path).resolve()
    if file.is_relative_to(root) and file.is_file() and file.name != "index.html":
        return file
    return None


# Serve React static files in production
_FRONTEND_DIST = Path(__file__).parent.parent.parent / "frontend" / "dist"
# The web app manifest (phones read it to install Caspian and list it as a share target).
import mimetypes
mimetypes.add_type("application/manifest+json", ".webmanifest")
if (_FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=_FRONTEND_DIST / "assets"), name="assets")


# Registered even without a build, so the traversal tests run against this same
# route in CI (where the tests run before the frontend is built).
@app.get("/{path:path}")
def serve_spa(path: str):
    dist = _FRONTEND_DIST
    if not (dist / "index.html").is_file():
        raise HTTPException(status_code=404, detail="Not found")
    file = spa_file(dist, path)
    if file is not None:
        return FileResponse(file)
    # The page itself must be checked on every visit: it names the build's
    # hashed files, so a phone that kept an old copy kept the old app after a
    # deploy (2026-12-13). "no-cache" lets it keep a copy but ask first
    # (https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control).
    return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})
