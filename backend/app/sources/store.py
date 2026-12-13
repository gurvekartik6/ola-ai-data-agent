"""Enforce the account boundary in both application queries and PostgreSQL RLS."""
from contextlib import contextmanager
from uuid import uuid4
from fastapi import HTTPException
from psycopg.types.json import Jsonb
from app.auth.database import workspace_connect

@contextmanager
def scoped(account_id):
    with workspace_connect() as conn:
        conn.execute("SELECT set_config('datahelm.account_id', %s, true)", (str(account_id),))
        yield conn

def get_source(account_id, source_id):
    with scoped(account_id) as conn:
        row = conn.execute("SELECT * FROM workspace.data_sources WHERE id=%s AND account_id=%s", (source_id, account_id)).fetchone()
    if not row:
        raise HTTPException(404, "Data source not found.")
    if row["kind"] == "file":
        # JSONB objects do not preserve key ordering; reconstruct rows by name.
        row["file_rows"] = [[record.get(c) for c in row["catalog"]["data"]] for record in row["file_rows"]]
    return row

def list_sources(account_id):
    with scoped(account_id) as conn:
        return conn.execute("""SELECT id,name,kind,catalog,created_at,refreshed_at,refresh_minutes
            FROM workspace.data_sources WHERE account_id=%s ORDER BY created_at DESC""", (account_id,)).fetchall()

def create_source(account_id, name, kind, catalog, config=None, encrypted=None, rows=None, refresh_minutes=60):
    with scoped(account_id) as conn:
        # Serialize quota checks per account without a global lock.
        conn.execute("SELECT id FROM workspace.accounts WHERE id=%s FOR UPDATE", (account_id,))
        count = conn.execute("SELECT count(*) AS n FROM workspace.data_sources WHERE account_id=%s", (account_id,)).fetchone()["n"]
        if count >= 10:
            raise HTTPException(409, "Workspace limit of 10 sources reached.")
        return conn.execute("""INSERT INTO workspace.data_sources
            (id,account_id,name,kind,catalog,config,encrypted_password,file_rows,refreshed_at,refresh_minutes)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,now(),%s) RETURNING id,name,kind,catalog,refreshed_at""",
            (uuid4(),account_id,name,kind,Jsonb(catalog),Jsonb(config or {}),encrypted,
             Jsonb([dict(zip(catalog['data'], row)) for row in rows]) if rows is not None else None,refresh_minutes)).fetchone()

def record_refresh(account_id, source_id, catalog=None):
    with scoped(account_id) as conn:
        if catalog is not None:
            conn.execute("UPDATE workspace.data_sources SET catalog=%s,refreshed_at=now() WHERE id=%s AND account_id=%s",
                         (Jsonb(catalog),source_id,account_id))
        conn.execute("INSERT INTO workspace.source_sync_runs(id,account_id,source_id,status) VALUES (%s,%s,%s,%s)",
                     (uuid4(),account_id,source_id,"success" if catalog is not None else "failed"))

def sync_history(account_id):
    with scoped(account_id) as conn:
        return conn.execute("""SELECT source_id,status,created_at FROM workspace.source_sync_runs
            WHERE account_id=%s ORDER BY created_at DESC LIMIT 100""", (account_id,)).fetchall()
