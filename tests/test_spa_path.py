"""The page server hands out only the built frontend, never a file outside it."""
import pytest
from fastapi.testclient import TestClient

from caspian import api


@pytest.mark.parametrize("path", [
    "/../pyproject.toml",
    "/%2e%2e/pyproject.toml",
    "/..%2fpyproject.toml",
    "/%2e%2e%2f%2e%2e%2fpyproject.toml",
    "/..%2f..%2fpyproject.toml",
    "/..%2f..%2f..%2f..%2f..%2f..%2fetc%2fpasswd",
    "/assets/..%2f..%2f..%2fpyproject.toml",
])
def test_no_file_outside_the_build(path):
    if not api._FRONTEND_DIST.exists():
        pytest.skip("no frontend build")
    r = TestClient(api.app).get(path)
    assert "[project]" not in r.text and "root:" not in r.text


def test_spa_file_stays_inside_the_build(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "favicon.svg").write_text("<svg/>")
    (dist / "index.html").write_text("<html/>")
    (tmp_path / "secret.txt").write_text("secret")
    assert api.spa_file(dist, "favicon.svg") == (dist / "favicon.svg").resolve()
    assert api.spa_file(dist, "index.html") is None
    assert api.spa_file(dist, "../secret.txt") is None
    assert api.spa_file(dist, "assets/../../secret.txt") is None
    assert api.spa_file(dist, "/etc/passwd") is None
    assert api.spa_file(dist, "missing.js") is None
