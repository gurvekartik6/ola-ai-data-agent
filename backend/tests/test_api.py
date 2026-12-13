"""Test account-protected routes and password/token primitives."""
from datetime import datetime, timezone
from uuid import uuid4
from fastapi.testclient import TestClient
from app import main
from app.auth.router import current_user
from app.auth.security import hash_password, verify_password, new_token, token_digest

def test_password_hash_and_tokens():
    password = "correct-horse-battery-staple"
    encoded = hash_password(password)
    assert encoded != password and encoded.startswith("$argon2id$")
    assert verify_password(password, encoded)
    assert not verify_password("wrong-password", encoded)
    token = new_token()
    assert token != token_digest(token)
    assert len(token_digest(token)) == 64

def test_workspace_auth():
    client = TestClient(main.app)
    assert client.get("/api/session").status_code == 401
    assert client.get("/api/conversations").status_code == 401

def test_authenticated_probe(monkeypatch):
    user = {"id": uuid4(), "name":"Test User", "email":"test@example.com", "expires_at":datetime.now(timezone.utc)}
    main.app.dependency_overrides[current_user] = lambda: user
    try:
        monkeypatch.setattr(main, "generate", lambda *args: "DATAHELM_OK")
        client = TestClient(main.app)
        assert client.get("/api/session").json()["user"]["name"] == "Test User"
        assert client.post("/api/ai/check").json() == {"status":"ok"}
    finally:
        main.app.dependency_overrides.clear()

def test_ownership_denied():
    from app.workspace import require_conversation
    from fastapi import HTTPException
    import pytest
    class Missing:
        def execute(self, query, params):
            assert "account_id=%s" in query
            return self
        def fetchone(self):
            return None
    with pytest.raises(HTTPException) as exc:
        require_conversation(Missing(), uuid4(), uuid4())
    assert exc.value.status_code == 404

def test_ingestion_header_rejected(tmp_path):
    from scripts.ingest import ingest
    import pytest
    (tmp_path / "users.csv").write_text("unexpected\n")
    with pytest.raises(ValueError, match="expected columns"):
        ingest(tmp_path, "not-a-connection-string")
