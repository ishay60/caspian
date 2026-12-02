"""Every example song must go through the API endpoints the paste box uses
without an error. Catches crashes like the preview bug that reached prod."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from caspian.api import app

client = TestClient(app)
EXAMPLES = sorted((Path(__file__).parents[2] / "examples").iterdir())

# Inputs the UI's own sample buttons and users commonly paste.
SNIPPETS = {
    "chord lines, no bars": "key: Am\n\n[intro]\nAm Am D D Am Am D D\nC C Am B Em Em Em E\n",
    "bar notation": "key: Am\n\n[verse]\n| Am | F C G E7 Am | Dm | E7(b9) |\n",
    "chords only, no key": "C G Am F\n",
}


def _cases():
    yield from ((p.name, p.read_text(encoding="utf-8")) for p in EXAMPLES)
    yield from SNIPPETS.items()


@pytest.mark.parametrize("name,text", list(_cases()), ids=lambda v: v if isinstance(v, str) and len(v) < 40 else "")
def test_paste_box_endpoints(name, text):
    preview = client.post("/api/detect-format", json={"text": text}).json()
    assert preview.get("error") is None, f"{name}: preview error {preview.get('error')}"
    assert preview["preview"]["sections"], f"{name}: preview has no sections"

    resp = client.post("/api/analyze", json={"text": text})
    assert resp.status_code == 200, f"{name}: analyze {resp.status_code} {resp.text[:300]}"
    assert any(s["chords"] for s in resp.json()["sections"]), f"{name}: no chords analysed"


def test_slash_chord_keeps_sharp_bass():
    # A/C# was analysed as A/C: the chord regex dropped '#' after the slash.
    resp = client.post("/api/analyze", json={"text": "key: Am\n\n[verse]\nDm A/C# | נחמד דבר שיקרה עד\n"})
    symbols = [c["symbol"] for s in resp.json()["sections"] for c in s["chords"]]
    assert "A/C#" in symbols, symbols
