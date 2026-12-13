"""Schema-independent, bounded CSV parsing and isolated analytical execution."""
import csv
import io
import json
import math
import re
import sqlite3
import time

MAX_BYTES = 20_000_000
MAX_ROWS = 100_000
MAX_COLUMNS = 100
MAX_CELLS = 2_000_000
CHUNK_ROWS = 1_000
CHUNK_BYTES = 512_000
MAX_CELL = 4_000
MAX_RESULTS = 200
MAX_RESULT_BYTES = 1_000_000
NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
NUMBER = re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")
FUNCTIONS = {"count","sum","avg","min","max","round","coalesce","lower","upper","abs","length",
             "trim","ltrim","rtrim","substr","replace","nullif","total","date","strftime","julianday",
             "row_number","rank","dense_rank","lag","lead"}

def normalize_headers(headers):
    if not headers or len(headers) > MAX_COLUMNS:
        raise ValueError("CSV must contain 1 to 100 columns.")
    used, columns = set(), []
    for i, original in enumerate(headers, 1):
        if len(original)>150 or "\x00" in original:
            raise ValueError("A column heading is too long or invalid.")
        base = re.sub(r"[^a-z0-9_]+","_",original.strip().lower()).strip("_")[:50] or f"column_{i}"
        if base[0].isdigit():
            base = "c_" + base
        key, suffix = base, 2
        while key in used:
            key = f"{base}_{suffix}"
            suffix += 1
        used.add(key)
        columns.append({"name":key,"original":original,"type":"INTEGER","missing":0,"present":0})
    return columns

def infer(value):
    if NUMBER.fullmatch(value) and len(value)<=15:
        try:
            if "." not in value:
                return "INTEGER"
            if math.isfinite(float(value)):
                return "REAL"
        except ValueError:
            pass
    return "TEXT"

def ingest_stream(binary, delimiter, write_chunk):
    """Parse all rows transactionally via a caller-supplied chunk sink."""
    if delimiter not in {",",";","\t","|"}:
        raise ValueError("Unsupported delimiter.")
    binary.seek(0,2)
    size = binary.tell()
    binary.seek(0)
    if not 0 < size <= MAX_BYTES:
        raise ValueError("CSV must be nonempty and no larger than 20 MB.")
    text = io.TextIOWrapper(binary,encoding="utf-8-sig",newline="")
    try:
        reader=csv.reader(text,delimiter=delimiter,strict=True)
        columns=normalize_headers(next(reader,[]))
        rows, chunk, byte_estimate, number=0,[],0,0
        def flush():
            nonlocal chunk,byte_estimate,number
            if chunk:
                write_chunk(number,chunk)
                number+=1
                chunk=[]
                byte_estimate=0
        for row in reader:
            if not row:  # Blank physical lines are not data records.
                continue
            if len(row)!=len(columns):
                raise ValueError(f"Record {rows+1} has an unexpected column count.")
            rows+=1
            if rows>MAX_ROWS or rows*len(columns)>MAX_CELLS:
                raise ValueError("CSV exceeds 100,000 records or 2 million cells; no partial dataset was saved.")
            values=[]
            for col,value in zip(columns,row):
                if len(value)>MAX_CELL or "\x00" in value:
                    raise ValueError(f"Record {rows} has an oversized or invalid cell.")
                if not value.strip():
                    values.append(None)
                    col["missing"]+=1
                    continue
                values.append(value)
                col["present"]+=1
                detected=infer(value)
                if detected=="TEXT":
                    col["type"]="TEXT"
                elif detected=="REAL" and col["type"]=="INTEGER":
                    col["type"]="REAL"
            estimated=len(json.dumps(values,ensure_ascii=False).encode("utf-8"))+2
            if estimated>CHUNK_BYTES:
                raise ValueError(f"Record {rows} exceeds the maximum chunk size.")
            if len(chunk)>=CHUNK_ROWS or byte_estimate+estimated>CHUNK_BYTES:
                flush()
            chunk.append(values)
            byte_estimate+=estimated
        flush()
        for col in columns:
            if not col.pop("present"):
                col["type"]="TEXT"
        return {"columns":columns,"row_count":rows,"chunk_count":number,"byte_count":size}
    except (csv.Error,UnicodeError) as exc:
        raise ValueError("Invalid UTF-8 CSV or malformed quoting.") from exc
    finally:
        text.detach()

def materialize(metadata, chunks, path):
    """Build a disposable database from all chunks exactly once per cache miss."""
    cols=metadata["columns"]
    if not cols or any(not NAME.fullmatch(c["name"]) or c["type"] not in {"TEXT","INTEGER","REAL"} for c in cols):
        raise ValueError("Invalid stored schema.")
    conn=sqlite3.connect(str(path))
    try:
        # Disposable cache; source data remains durable in Neon.
        conn.execute("PRAGMA page_size=4096")
        conn.execute("PRAGMA max_page_count=16384")
        conn.execute("PRAGMA synchronous=OFF")
        conn.execute("CREATE TABLE data ("+",".join('"'+c["name"]+'" '+c["type"] for c in cols)+")")
        insert="INSERT INTO data VALUES ("+",".join("?" for _ in cols)+")"
        loaded=0
        for chunk in chunks:
            conn.executemany(insert,chunk)
            loaded+=len(chunk)
        if loaded!=metadata["row_count"]:
            raise ValueError("Dataset integrity check failed.")
        conn.commit()
    except sqlite3.Error as exc:
        raise ValueError("Dataset materialization failed or exceeded cache capacity.") from exc
    finally:
        conn.close()

def execute_query(metadata,path,statement):
    """Fresh read-only connection to the already materialized dataset."""
    if not isinstance(statement,str) or len(statement)>12000:
        raise ValueError("Invalid SQL length.")
    statement=statement.strip().removesuffix(";").strip()
    if not re.match(r"(?is)^select\\b",statement):
        raise ValueError("Only a SELECT query is allowed.")
    conn=sqlite3.connect(path.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    try:
        conn.execute("PRAGMA temp_store=FILE")
        conn.execute("PRAGMA query_only=ON")
        conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,2_000_000)
        conn.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH,16_000)
        conn.setlimit(sqlite3.SQLITE_LIMIT_COLUMN,150)
        conn.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH,100)
        read_data=False
        def authorize(action,arg1,arg2,db,trigger):
            nonlocal read_data
            if action==sqlite3.SQLITE_SELECT:
                return sqlite3.SQLITE_OK
            if action==sqlite3.SQLITE_READ and arg1=="data" and db in {"main",None}:
                read_data=True
                return sqlite3.SQLITE_OK
            if action==sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() in FUNCTIONS:
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY
        conn.set_authorizer(authorize)
        deadline=time.monotonic()+5
        conn.set_progress_handler(lambda:int(time.monotonic()>deadline),1000)
        bounded="SELECT * FROM (\n"+statement+"\n) AS result LIMIT 201"
        cursor=conn.execute(bounded)
        if not read_data:
            raise ValueError("Query must reference the uploaded dataset.")
        names=[d[0] for d in cursor.description]
        if len(names)!=len(set(names)):
            raise ValueError("Query output columns must have unique aliases.")
        output=[]
        size=0
        truncated=False
        for row in cursor:
            if len(output)>=MAX_RESULTS:
                truncated=True
                break
            record=dict(zip(names,row))
            encoded=json.dumps(record,ensure_ascii=False,allow_nan=False)
            size+=len(encoded.encode("utf-8"))
            if size>MAX_RESULT_BYTES:
                truncated=True
                break
            output.append(record)
        return {"sql":statement,"rows":output,"truncated":truncated,"analyzed_rows":metadata["row_count"]}
    except (sqlite3.Error,OverflowError,ValueError,TypeError) as exc:
        raise ValueError("Query was invalid, exceeded a resource limit, or used a forbidden operation.") from exc
    finally:
        conn.close()
