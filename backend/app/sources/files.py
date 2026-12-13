"""Bounded file ingestion, deterministic transformations, isolated SQL execution."""
import csv
import io
import math
import re
import sqlite3
import time
import zipfile
from datetime import date, datetime
from openpyxl import load_workbook

MAX_BYTES = 5_000_000
MAX_ROWS = 25_000
MAX_COLUMNS = 80
MAX_CELLS = 500_000
IDENTIFIER = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")

def normalize_headers(values):
    if not values or len(values) > MAX_COLUMNS:
        raise ValueError("Invalid column count.")
    headers = [re.sub(r"[^a-z0-9_]", "_", str(v or "").strip().lower()) for v in values]
    headers = ["c_" + h if h and h[0].isdigit() else h for h in headers]
    if any(not IDENTIFIER.fullmatch(h) for h in headers) or len(set(headers)) != len(headers):
        raise ValueError("Column names must be unique after normalization.")
    return headers

def clean_cell(value):
    if value is None or value == "":
        return None
    if isinstance(value, (datetime,date)):
        return value.isoformat()
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int,float)):
        if not math.isfinite(value) or abs(value) > 1e15:
            return str(value)
        return value
    value = str(value)
    if len(value) > 4000 or "\x00" in value:
        raise ValueError("Unsupported cell content.")
    return value

def parse_file(filename, content):
    if len(content) > MAX_BYTES:
        raise ValueError("Upload exceeds 5 MB.")
    if filename.lower().endswith(".csv"):
        reader = csv.reader(io.StringIO(content.decode("utf-8-sig"), newline=""))
        return collect(reader)
    if filename.lower().endswith(".xlsx"):
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            entries = archive.infolist()
            if len(entries) > 300 or sum(e.file_size for e in entries) > 30_000_000:
                raise ValueError("Workbook expands beyond the allowed limit.")
        book = load_workbook(io.BytesIO(content), read_only=True, data_only=True, keep_links=False)
        try:
            return collect(book.worksheets[0].iter_rows(values_only=True))
        finally:
            book.close()
    raise ValueError("Only CSV and XLSX are supported.")

def collect(reader):
    reader = iter(reader)
    columns = normalize_headers(list(next(reader, [])))
    rows = []
    for row in reader:
        if len(row) != len(columns):
            raise ValueError("Malformed row.")
        if len(rows) >= MAX_ROWS or (len(rows)+1)*len(columns) > MAX_CELLS:
            raise ValueError("Dataset exceeds the row or cell limit.")
        rows.append([clean_cell(v) for v in row])
    types = {}
    for i, name in enumerate(columns):
        present = [row[i] for row in rows if row[i] is not None]
        # Preserve leading-zero identifiers as text. Infer only simple numbers.
        numeric = present and all(isinstance(v,(int,float)) or re.fullmatch(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?",str(v)) for v in present)
        if numeric and all(len(str(v)) <= 15 for v in present):
            types[name] = "REAL"
            for row in rows:
                if row[i] is not None:
                    row[i] = float(row[i])
        else:
            types[name] = "TEXT"
            for row in rows:
                if row[i] is not None:
                    row[i] = str(row[i])
    return {"data":types},rows

def profile(catalog, rows):
    cols = list(catalog["data"])
    return {"rows":len(rows),"columns":len(cols),
            "missing":{c:sum(row[i] is None for row in rows) for i,c in enumerate(cols)}}

def transform(catalog, rows, operation):
    if operation == "trim":
        return [[v.strip() or None if isinstance(v,str) else v for v in row] for row in rows]
    if operation == "drop_missing":
        return [row for row in rows if all(v is not None for v in row)]
    if operation == "deduplicate":
        return [list(row) for row in dict.fromkeys(tuple(r) for r in rows)]
    raise ValueError("Unsupported transformation.")

def query_file(catalog, rows, statement):
    # The database is ephemeral and contains only this account's selected file.
    from app.sql_policy import validate_sql
    safe = validate_sql(statement, tables={"data"}, dialect="sqlite")
    cols = catalog["data"]
    with sqlite3.connect(":memory:") as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("CREATE TABLE data (" + ",".join('"'+c+'" '+t for c,t in cols.items()) + ")")
        conn.executemany("INSERT INTO data VALUES (" + ",".join("?" for _ in cols) + ")", rows)
        def authorize(action,arg1,arg2,db,trigger):
            if action == sqlite3.SQLITE_SELECT:
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_READ and arg1 == "data":
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() in {"count","sum","avg","min","max","round","coalesce","lower","upper","abs"}:
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY
        conn.set_authorizer(authorize)
        deadline = time.monotonic()+3
        conn.set_progress_handler(lambda: int(time.monotonic()>deadline),1000)
        return safe,[dict(row) for row in conn.execute(safe).fetchmany(200)]
