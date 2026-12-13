"""Verify authenticated API boundaries without external services."""
from types import SimpleNamespace
from fastapi.testclient import TestClient
from pydantic import SecretStr
from app import main

def test_workspace_auth(monkeypatch):
    monkeypatch.setattr(main, "get_settings", lambda: SimpleNamespace(app_token=SecretStr("test-token")))
    client = TestClient(main.app)
    assert client.get("/api/session").status_code == 401
    assert client.get("/api/session", headers={"Authorization":"Bearer test-token"}).json() == {"authenticated": True}

def test_provider_probe(monkeypatch):
    monkeypatch.setattr(main, "get_settings", lambda: SimpleNamespace(app_token=SecretStr("test-token")))
    monkeypatch.setattr(main, "generate", lambda *args: "DATAHELM_OK")
    client = TestClient(main.app)
    assert client.post("/api/ai/check", headers={"Authorization":"Bearer test-token"}).json() == {"status":"ok"}

def test_ingestion_header_rejected(tmp_path):
    from scripts.ingest import ingest
    import pytest
    (tmp_path / "users.csv").write_text("unexpected\n")
    with pytest.raises(ValueError, match="expected columns"):
        ingest(tmp_path, "not-a-connection-string")
