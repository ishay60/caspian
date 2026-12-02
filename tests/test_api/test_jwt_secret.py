import importlib

import pytest

import caspian.auth.service as service


def test_missing_secret_on_fly_refuses_to_start(monkeypatch):
    monkeypatch.delenv("CASPIAN_JWT_SECRET", raising=False)
    monkeypatch.setenv("FLY_APP_NAME", "caspian")
    with pytest.raises(RuntimeError):
        importlib.reload(service)
    monkeypatch.delenv("FLY_APP_NAME")
    importlib.reload(service)  # restore module for other tests
    assert service.JWT_SECRET == "caspian-dev-secret"
