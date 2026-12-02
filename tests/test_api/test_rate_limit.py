"""Live bug (2026-12-02): hitting the search limit returned a bare 500, and on
Fly every visitor shared one budget (the limiter keyed on the proxy's IP)."""

from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from caspian import api


def _search(client, ip):
    return client.get("/api/search-songs", params={"q": "x", "source": "ug"}, headers={"Fly-Client-IP": ip})


def test_over_the_limit_is_a_429_with_a_plain_message_and_per_visitor():
    with patch.object(api, "_rate_limiter", api.RateLimiter(requests_per_minute=2)), \
         patch.object(api.UltimateGuitarSource, "search", AsyncMock(return_value=[])):
        client = TestClient(api.app, raise_server_exceptions=False)
        assert _search(client, "1.1.1.1").status_code == 200
        assert _search(client, "1.1.1.1").status_code == 200
        over = _search(client, "1.1.1.1")
        assert over.status_code == 429
        assert "too many" in over.json()["detail"].lower()
        assert _search(client, "2.2.2.2").status_code == 200  # someone else is not blocked
