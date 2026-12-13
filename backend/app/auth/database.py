"""Separate database credentials for account and workspace writes."""
import psycopg
from psycopg.rows import dict_row
from fastapi import HTTPException
from config.settings import get_settings

def workspace_connect():
    dsn = get_settings().workspace_database_url
    if not dsn:
        raise HTTPException(503, "Workspace database is not configured.")
    return psycopg.connect(dsn.get_secret_value(), connect_timeout=5,
                           row_factory=dict_row, options="-c statement_timeout=5000 -c lock_timeout=3000")
