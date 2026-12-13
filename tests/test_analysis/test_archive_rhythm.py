"""The archive rhythm is off unless switched on, and its tab columns match the player's."""
from fastapi.testclient import TestClient

from caspian.analysis import archive_rhythm
from caspian.api import app

STAFF = {
    "tuning": ["E4", "B3", "G3", "D3", "A2", "E2"], "bars": 1,
    "events": [
        {"bar": 0, "frets": ["6:0", "5:2"]},
        {"bar": 0, "frets": ["x:3"]},        # not a note: skipped, as the player skips it
        {"bar": 0, "frets": ["1:3"]},
        {"bar": 1, "frets": ["1:5"]},        # past the staff's bars: skipped
    ],
}


def test_off_by_default(monkeypatch):
    monkeypatch.delenv("CASPIAN_SERVE_ARCHIVE", raising=False)
    assert not archive_rhythm.enabled()
    assert archive_rhythm.find_rhythm("anything", [STAFF]) is None
    r = TestClient(app).post("/api/archive-rhythm", json={"title": "anything", "staves": [STAFF]})
    assert r.status_code == 404


def test_switch_without_a_database_stays_off(monkeypatch, tmp_path):
    monkeypatch.setenv("CASPIAN_SERVE_ARCHIVE", "1")
    monkeypatch.setenv("CASPIAN_ARCHIVE_DB", str(tmp_path / "missing.sqlite"))
    assert not archive_rhythm.enabled()


def test_columns_are_the_players_columns_as_pitches():
    assert archive_rhythm.columns([STAFF]) == [(40, 47), (67,)]
