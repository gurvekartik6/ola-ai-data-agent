"""Bounded PostgreSQL connection reuse with transaction-local account isolation."""
from contextlib import contextmanager
from threading import Lock
from time import perf_counter
import logging
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from fastapi import HTTPException
from config.settings import get_settings

log = logging.getLogger("uvicorn.error")
_pool = None
_pool_lock = Lock()


def get_pool():
    global _pool
    dsn = get_settings().workspace_database_url
    if not dsn:
        raise HTTPException(503, "Workspace database is not configured.")
    with _pool_lock:
        if _pool is None:
            pool = ConnectionPool(
                conninfo=dsn.get_secret_value(),
                kwargs={"connect_timeout": 15, "row_factory": dict_row,
                        "prepare_threshold": None},
                min_size=1, max_size=4, open=False, timeout=20,
                max_idle=120, max_lifetime=600,
                name="datahelm-workspace",
            )
            pool.open(wait=False)
            _pool = pool
        return _pool


def close_pool():
    global _pool
    with _pool_lock:
        if _pool is not None:
            _pool.close()
            _pool = None


@contextmanager
def workspace_connect():
    """Commit or roll back before returning the connection to the pool."""
    start = perf_counter()
    try:
        with get_pool().connection() as conn:
            acquired = perf_counter()
            # No session-wide settings: safe with Neon's transaction pooler.
            conn.execute("SET LOCAL statement_timeout = '10s'")
            conn.execute("SET LOCAL lock_timeout = '3s'")
            yield conn
        elapsed = perf_counter() - start
        if elapsed >= 1:
            log.info("workspace_db checkout_ms=%.1f transaction_ms=%.1f",
                     (acquired-start)*1000, (perf_counter()-acquired)*1000)
    except Exception:
        # Never log the URI, query parameters, tokens or uploaded records.
        raise
