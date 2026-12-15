"""Shared fixtures for tests."""

import pytest
from caspian.models.key import Key
from caspian.parsing.chord_parser import parse_chord


@pytest.fixture
def key_am():
    """A natural minor key."""
    return Key.from_name("A", "natural_minor")


@pytest.fixture
def key_am_harmonic():
    """A harmonic minor key."""
    return Key.from_name("A", "harmonic_minor")


@pytest.fixture
def key_c_major():
    """C major key."""
    return Key.from_name("C", "major")


@pytest.fixture
def yom_shishi_chorus_chords():
    """Ground truth chorus chords for יום שישי חזר in chronological order."""
    symbols = ["Am/E", "D#dim", "F#dim", "F", "D", "Am", "E", "Dm"]
    return [parse_chord(s) for s in symbols]


@pytest.fixture(autouse=True)
def _fresh_search_cache(tmp_path, monkeypatch):
    """Each test searches the (fake) sites itself, not a cache left by another test."""
    from caspian import api
    from caspian.sources.cache import SearchCache

    monkeypatch.setattr(api, "search_cache", SearchCache(tmp_path / "search_results"))
    # Nor a site left resting by another test's failed search.
    monkeypatch.setattr(api, "_site_resting_until", {})


@pytest.fixture(autouse=True)
def _fresh_writeup_cache(tmp_path, monkeypatch):
    """Each test asks the (fake) model itself, not a write-up cached by another test."""
    from caspian.analysis import llm_analysis

    monkeypatch.setattr(llm_analysis, "writeup_cache", llm_analysis.WriteupCache(tmp_path / "writeups"))


@pytest.fixture(autouse=True)
def _fresh_rate_limits():
    """Each test starts with empty per-minute budgets: the whole suite runs from
    one address ("testclient"), far faster than any visitor."""
    from caspian import api
    for limiter in (api._rate_limiter, api._auth_limiter, api._send_limiter, api._heavy_limiter, api._scan_limiter):
        limiter.requests.clear()
    yield
