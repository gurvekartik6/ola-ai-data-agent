"""Separate database credentials for account and workspace writes."""
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row
from fastapi import HTTPException

from config.settings import get_settings


@contextmanager
def workspace_connect():
    """Open a bounded transaction compatible with Neon's transaction pooler."""
    dsn = get_settings().workspace_database_url
    if not dsn:
        raise HTTPException(503, "Workspace database is not configured.")

    # PgBouncer may reject PostgreSQL settings passed as startup options.
    # Apply timeouts within the transaction instead of the startup packet.
    with psycopg.connect(
        dsn.get_secret_value(),
        connect_timeout=15,
        row_factory=dict_row,
        prepare_threshold=None,
    ) as conn:
        conn.execute("SET LOCAL statement_timeout = '10s'")
        conn.execute("SET LOCAL lock_timeout = '3s'")
        yield conn
