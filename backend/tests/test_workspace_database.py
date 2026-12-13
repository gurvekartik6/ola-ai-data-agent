"""Ensure workspace timeouts are set inside the transaction, not at startup."""
from contextlib import contextmanager
from types import SimpleNamespace
from pydantic import SecretStr
from app.auth import database


def test_workspace_connection_sets_local_timeouts(monkeypatch):
    commands = []
    connection = SimpleNamespace(execute=commands.append)

    @contextmanager
    def fake_connect(dsn, **kwargs):
        assert "options" not in kwargs
        assert kwargs["prepare_threshold"] is None
        assert kwargs["connect_timeout"] == 15
        yield connection

    monkeypatch.setattr(database, "get_settings", lambda: SimpleNamespace(
        workspace_database_url=SecretStr("postgresql://test@localhost/test")
    ))
    monkeypatch.setattr(database.psycopg, "connect", fake_connect)
    with database.workspace_connect() as conn:
        assert conn is connection
    assert commands == [
        "SET LOCAL statement_timeout = '10s'",
        "SET LOCAL lock_timeout = '3s'",
    ]
