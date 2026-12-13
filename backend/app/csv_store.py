"""Persist CSV chunks atomically, with account predicates and database RLS."""
from contextlib import contextmanager
import logging
from time import perf_counter
from uuid import uuid4
from fastapi import HTTPException
from psycopg.types.json import Jsonb
from app.auth.database import workspace_connect
from app.csv_engine import ingest_stream, materialize, execute_query, MAX_BYTES
from app.analysis_cache import cache

timing_log=logging.getLogger("uvicorn.error")

@contextmanager
def scoped(account_id):
    with workspace_connect() as conn:
        conn.execute("SELECT set_config('datahelm.account_id',%s,true)",(str(account_id),))
        yield conn

def dataset_summaries(conn,account_id):
    return conn.execute("""SELECT id,name,byte_count,row_count,chunk_count,created_at
        FROM workspace.csv_datasets WHERE account_id=%s ORDER BY created_at DESC""",(account_id,)).fetchall()

def list_datasets(account_id):
    with scoped(account_id) as conn:
        return dataset_summaries(conn,account_id)

def require_dataset(conn,account_id,dataset_id):
    row=conn.execute("""SELECT id,name,byte_count,row_count,chunk_count,metadata,created_at
        FROM workspace.csv_datasets WHERE id=%s AND account_id=%s""",(dataset_id,account_id)).fetchone()
    if not row:
        raise HTTPException(404,"Dataset not found.")
    return row

def get_dataset(account_id,dataset_id):
    with scoped(account_id) as conn:
        return require_dataset(conn,account_id,dataset_id)

def save_dataset(account_id,name,binary,delimiter):
    binary.seek(0,2)
    size=binary.tell()
    binary.seek(0)
    if not 0<size<=MAX_BYTES:
        raise ValueError("CSV must be nonempty and no larger than 20 MB.")
    dataset_id=uuid4()
    with scoped(account_id) as conn:
        conn.execute("SELECT id FROM workspace.accounts WHERE id=%s FOR UPDATE",(account_id,))
        quota=conn.execute("""SELECT count(*) AS n,coalesce(sum(byte_count),0) AS bytes
            FROM workspace.csv_datasets WHERE account_id=%s""",(account_id,)).fetchone()
        if quota["n"]>=10 or quota["bytes"]+size>60_000_000:
            raise HTTPException(409,"Workspace limit: 10 datasets and 60 MB of source files.")
        conn.execute("INSERT INTO workspace.csv_datasets(id,account_id,name,byte_count) VALUES (%s,%s,%s,%s)",
                     (dataset_id,account_id,name,size))
        def sink(index,rows):
            conn.execute("""INSERT INTO workspace.csv_chunks(account_id,dataset_id,chunk_no,rows_json)
                VALUES (%s,%s,%s,%s)""",(account_id,dataset_id,index,Jsonb(rows)))
        metadata=ingest_stream(binary,delimiter,sink)
        return conn.execute("""UPDATE workspace.csv_datasets SET row_count=%s,chunk_count=%s,metadata=%s
            WHERE id=%s AND account_id=%s RETURNING id,name,row_count,chunk_count,byte_count,metadata,created_at""",
            (metadata["row_count"],metadata["chunk_count"],Jsonb(metadata),dataset_id,account_id)).fetchone()

def preview(account_id,dataset_id):
    with scoped(account_id) as conn:
        row=require_dataset(conn,account_id,dataset_id)
        chunk=conn.execute("""SELECT rows_json FROM workspace.csv_chunks
            WHERE dataset_id=%s AND account_id=%s ORDER BY chunk_no LIMIT 1""",(dataset_id,account_id)).fetchone()
        names=[c["name"] for c in row["metadata"]["columns"]]
        return {"dataset":row,"sample":[dict(zip(names,r)) for r in (chunk["rows_json"][:10] if chunk else [])]}

def query_dataset(account_id,dataset_id,statement):
    key=(str(account_id),str(dataset_id))
    # Verify ownership on every request, including cache hits.
    row=None
    started=perf_counter()
    cache_miss=False
    def verify():
        nonlocal row
        row=get_dataset(account_id,dataset_id)
    def build(path):
        nonlocal cache_miss
        cache_miss=True
        with scoped(account_id) as conn:
            current=require_dataset(conn,account_id,dataset_id)
            with conn.cursor(name="csv_analysis_chunks") as cur:
                cur.itersize=8
                cur.execute("""SELECT chunk_no,rows_json FROM workspace.csv_chunks
                    WHERE dataset_id=%s AND account_id=%s ORDER BY chunk_no""",(dataset_id,account_id))
                def stream():
                    expected=0
                    for chunk in cur:
                        if chunk["chunk_no"]!=expected:
                            raise ValueError("Dataset chunk integrity check failed.")
                        expected+=1
                        yield chunk["rows_json"]
                    if expected!=current["chunk_count"]:
                        raise ValueError("Dataset chunk count mismatch.")
                materialize(current["metadata"],stream(),path)
    with cache.lease(key,build,authorize=verify) as path:
        ready=perf_counter()
        result=execute_query(row["metadata"],path,statement)
    timing_log.info("sql_timing cache=%s prepare_ms=%.1f execute_ms=%.1f",
                    "miss" if cache_miss else "hit",(ready-started)*1000,(perf_counter()-ready)*1000)
    return result

def delete_dataset(account_id,dataset_id):
    with scoped(account_id) as conn:
        require_dataset(conn,account_id,dataset_id)
        conn.execute("DELETE FROM workspace.csv_datasets WHERE id=%s AND account_id=%s",(dataset_id,account_id))
    cache.invalidate((str(account_id),str(dataset_id)))
