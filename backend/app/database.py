"""Database access with transaction boundaries and bounded execution."""
import psycopg
from psycopg.rows import dict_row
from config.settings import get_settings

def connect():
    return psycopg.connect(
        get_settings().database_url.get_secret_value(),
        connect_timeout=5, row_factory=dict_row
    )

def read_query(sql: str):
    # Read-only transactions complement the dedicated database role.
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SET TRANSACTION READ ONLY")
            cur.execute("SET LOCAL statement_timeout = '5s'")
            cur.execute("SET LOCAL lock_timeout = '2s'")
            cur.execute(sql)
            return cur.fetchmany(200)
