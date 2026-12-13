"""Import a canonical five-file CSV dataset atomically; never use the AI reader."""
import argparse
import csv
import os
from pathlib import Path
import psycopg
from psycopg import sql

COLUMNS = {
    "users": ("id", "name", "created_at"),
    "vehicles": ("id", "category"),
    "rides": ("id", "user_id", "vehicle_id", "distance_km", "status", "started_at"),
    "payments": ("id", "ride_id", "amount", "status"),
    "ratings": ("id", "ride_id", "score"),
}

def ingest(directory: Path, dsn: str):
    # Validate every header before opening a database transaction.
    for table, columns in COLUMNS.items():
        with (directory / f"{table}.csv").open(encoding="utf-8-sig", newline="") as file:
            if tuple(next(csv.reader(file), [])) != columns:
                raise ValueError(f"{table}.csv: expected columns {columns}")
    counts = {}
    with psycopg.connect(dsn, connect_timeout=10) as conn:
        with conn.cursor() as cur:
            # One complete dataset only. Lock tables to avoid concurrent imports.
            cur.execute("LOCK TABLE users, vehicles, rides, payments, ratings IN SHARE ROW EXCLUSIVE MODE")
            for table in COLUMNS:
                cur.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table)))
                if cur.fetchone()[0]:
                    raise ValueError("Target tables must be empty; no existing records were changed.")
            for table, columns in COLUMNS.items():
                query = sql.SQL("INSERT INTO {} ({}) OVERRIDING SYSTEM VALUE VALUES ({})").format(
                    sql.Identifier(table), sql.SQL(",").join(map(sql.Identifier, columns)),
                    sql.SQL(",").join(sql.Placeholder() for _ in columns))
                count = 0
                with (directory / f"{table}.csv").open(encoding="utf-8-sig", newline="") as file:
                    reader = csv.reader(file)
                    next(reader)
                    batch = []
                    for row in reader:
                        if len(row) != len(columns):
                            raise ValueError(f"{table}.csv: malformed record")
                        batch.append(row)
                        count += 1
                        if len(batch) == 1000:
                            cur.executemany(query, batch)
                            batch.clear()
                    if batch:
                        cur.executemany(query, batch)
                counts[table] = count
            # Repair identity sequences after explicit source IDs.
            for table in COLUMNS:
                cur.execute("SELECT pg_get_serial_sequence(%s, 'id')", (table,))
                sequence = cur.fetchone()[0]
                cur.execute(sql.SQL("SELECT max(id) FROM {}").format(sql.Identifier(table)))
                maximum = cur.fetchone()[0]
                if maximum is not None:
                    cur.execute("SELECT setval(%s::regclass, %s, true)", (sequence, maximum))
    return counts

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    dsn = os.environ.get("INGEST_DATABASE_URL")
    if not dsn:
        parser.error("Set INGEST_DATABASE_URL privately using an authorized import role.")
    print(ingest(args.directory, dsn))

if __name__ == "__main__":
    main()
