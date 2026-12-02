"""Live (2026-12-02): pasting text with no chords returned a bare 500."""

import pytest
from fastapi.testclient import TestClient

from caspian import api


@pytest.mark.parametrize("text", ["hello world", "שלום לכולם\nאיך הולך", "   "])
def test_text_without_chords_gets_a_plain_400(text):
    r = TestClient(api.app, raise_server_exceptions=False).post("/api/analyze", json={"text": text})
    assert r.status_code == 400
    assert "chords" in r.json()["detail"]
