"""Inspect CSV data without executing generated code or modifying live tables."""
import csv
import io

MAX_BYTES = 2_000_000
MAX_ROWS = 20_000

def profile_csv(content: bytes) -> dict:
    if len(content) > MAX_BYTES:
        raise ValueError("CSV exceeds the upload limit.")
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig"), newline=""))
    columns = reader.fieldnames or []
    if not columns or len(columns) > 100 or len(set(columns)) != len(columns):
        raise ValueError("CSV must contain unique column names (maximum 100).")
    missing = dict.fromkeys(columns, 0)
    count = 0
    for row in reader:
        count += 1
        if count > MAX_ROWS or None in row:
            raise ValueError("CSV exceeds row limit or has malformed records.")
        for column in columns:
            if not (row.get(column) or "").strip():
                missing[column] += 1
    return {"route": "etl", "columns": columns, "row_count": count,
            "missing_values": missing}
