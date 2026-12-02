from fastapi.testclient import TestClient

from caspian.api import app

client = TestClient(app)


def test_preview_of_chord_only_lines_lists_symbols():
    # The live bug: sections with plain chord lists (no | bars) crashed the preview.
    text = "key: Am\n\n[intro]\nAm Am D D Am Am D D\nC C Am B Em Em Em E\n"
    resp = client.post("/api/detect-format", json={"text": text})
    body = resp.json()
    assert resp.status_code == 200
    assert body.get("error") is None, body.get("error")
    assert body["preview"]["key"] == "Am"
    assert body["preview"]["sections"][0]["first_chords"] == ["Am", "Am", "D", "D", "Am"]
