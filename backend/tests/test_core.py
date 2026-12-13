"""Exercise the actual chunk parser and isolated SQLite execution."""
import io
import pytest
from app.csv_engine import ingest_stream,safe_query,CHUNK_ROWS

def parse(content,delimiter=","):
    chunks=[]
    meta=ingest_stream(io.BytesIO(content),delimiter,lambda n,rows:chunks.append(rows))
    return meta,chunks

def test_aggregates_cross_chunk_boundaries():
    raw=("category,value\n"+"a,2\n"*(CHUNK_ROWS+17)+"b,3\n"*31).encode()
    meta,chunks=parse(raw)
    assert meta["chunk_count"]==2
    assert meta["row_count"]==CHUNK_ROWS+48
    result=safe_query(meta,iter(chunks),"SELECT category, SUM(value) AS total FROM data GROUP BY category ORDER BY category")
    assert result["rows"]==[{"category":"a","total":2*(CHUNK_ROWS+17)},{"category":"b","total":93}]
    assert result["analyzed_rows"]==meta["row_count"]

def test_dynamic_headers_types_and_missing():
    meta,chunks=parse(b"\xef\xbb\xbfFull Name,Full Name,001,Total,\n\"Smith, A\",B,001,2.5,\n\"Line\nBreak\",D,002,3,ok\n")
    assert [c["name"] for c in meta["columns"]]==["full_name","full_name_2","c_001","total","column_5"]
    assert [c["type"] for c in meta["columns"]]==["TEXT","TEXT","TEXT","REAL","TEXT"]
    assert meta["columns"][-1]["missing"]==1
    assert safe_query(meta,chunks,"SELECT COUNT(*) AS n FROM data")["rows"]==[{"n":2}]
    assert safe_query(meta,chunks,"SELECT c_001 FROM data ORDER BY c_001")["rows"]==[{"c_001":"001"},{"c_001":"002"}]

def test_output_limit_is_not_input_limit():
    meta,chunks=parse(("value\n"+"\n".join(map(str,range(250)))+"\n").encode())
    result=safe_query(meta,chunks,"SELECT value FROM data ORDER BY value")
    assert result["analyzed_rows"]==250 and result["truncated"]
    assert len(result["rows"])==200

@pytest.mark.parametrize("sql",["DELETE FROM data","SELECT * FROM sqlite_master",
    "SELECT load_extension('x') FROM data","SELECT * FROM data; DELETE FROM data",
    "SELECT 1","SELECT * FROM pragma_table_info('data')","SELECT randomblob(10000000) FROM data"])
def test_forbidden_sql(sql):
    meta,chunks=parse(b"a\n1\n")
    with pytest.raises(ValueError):
        safe_query(meta,chunks,sql)

def test_invalid_records_and_separator():
    with pytest.raises(ValueError):
        parse(b"a,b\n1,2,3\n")
    meta,chunks=parse(b"a;b\n1;2\n",";")
    assert meta["row_count"]==1
    assert safe_query(meta,chunks,"SELECT SUM(b) AS total FROM data")["rows"]==[{"total":2}]
