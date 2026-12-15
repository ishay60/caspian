"""The server's own AI keys are for Pro accounts only (review 2026-12-02:
anonymous visitors could spend them through scan-sheet and llm-analyze)."""

from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from caspian import api
from caspian.auth import JsonFileUserRepository
from caspian.auth.middleware import get_current_user
from caspian.auth.models import UserDocument

PNG = ("s.png", b"\x89PNG\r\n\x1a\n", "image/png")


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "server-key")
    monkeypatch.setattr(api, "scan_sheet_image", AsyncMock(return_value={"sections": []}))
    monkeypatch.setattr(api, "scan_result_to_input_text", lambda r: "")
    monkeypatch.setattr(api, "generate_llm_analysis", AsyncMock(return_value={"sections": [], "overall_summary": "ok"}))
    monkeypatch.setattr(api, "user_repo", JsonFileUserRepository(base_dir=tmp_path / "users"))
    yield TestClient(api.app)
    api.app.dependency_overrides.clear()


def as_user(tier):
    # The token's tier claim is "pro" for everyone here: only the stored account counts.
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "u1", "tier": "pro"}
    stored = UserDocument(id="u1", email="u1@test", password_hash="x", tier=tier)
    api.user_repo.get = AsyncMock(return_value=stored)


def song():
    return TestClient(api.app).post("/api/analyze", json={"text": "[verse]\nC G Am F"}).json()


@pytest.mark.parametrize("tier", [None, "free"])
def test_scan_without_pro_or_own_key_is_refused(client, tier):
    if tier:
        as_user(tier)
    r = client.post("/api/scan-sheet", files={"file": PNG})
    assert r.status_code == 403
    api.scan_sheet_image.assert_not_called()


@pytest.mark.parametrize("tier", [None, "free"])
def test_narrative_without_pro_or_own_key_is_refused(client, tier):
    body = song()
    if tier:
        as_user(tier)
    r = client.post("/api/llm-analyze", json=body)
    assert r.status_code == 403
    api.generate_llm_analysis.assert_not_called()


def test_pro_uses_the_server_key(client):
    body = song()
    as_user("pro")
    assert client.post("/api/scan-sheet", files={"file": PNG}).status_code == 200
    assert client.post("/api/llm-analyze", json=body).status_code == 200


def test_own_key_works_signed_out(client):
    body = song()
    h = {"x-anthropic-api-key": "mine"}
    assert client.post("/api/scan-sheet", files={"file": PNG}, headers=h).status_code == 200
    assert client.post("/api/llm-analyze", json=body, headers=h).status_code == 200
    assert api.scan_sheet_image.call_args.kwargs["api_key"] == "mine"
