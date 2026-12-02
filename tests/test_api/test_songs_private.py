"""Live bug (2026-12-02): signed-out visitors all sent `x-user-id: local`, and
the server trusted it, so everyone shared (and could delete) one library."""

from fastapi.testclient import TestClient

from caspian import api


def test_the_cloud_library_needs_a_signed_in_user():
    client = TestClient(api.app)
    assert client.get("/api/songs", headers={"x-user-id": "local"}).status_code == 401
    body = {"title": "t", "artist": "a", "key_root": "", "key_mode": "", "input_text": "Am"}
    assert client.post("/api/songs", json=body, headers={"x-user-id": "someone-else"}).status_code == 401
