"""Atomically import the five original CSVs into private source tables."""
import argparse
import csv
import os
from pathlib import Path
import psycopg
from psycopg import sql

COLUMNS = {
    "users": ("user_id","first_name","last_name","email","phone","city","province","user_type","signup_date","is_active"),
    "vehicles": ("vehicle_id","driver_id","make","model","year","license_plate","color","is_active"),
    "rides": ("ride_id","rider_id","driver_id","requested_at","pickup_time","dropoff_time","pickup_latitude","pickup_longitude","dropoff_latitude","dropoff_longitude","distance_km","fare","surge_multiplier","status","cancellation_reason"),
    "payments": ("payment_id","ride_id","user_id","amount","payment_method","payment_status","transaction_id","payment_time"),
    "ratings": ("rating_id","ride_id","rider_id","driver_id","rating","comment","rated_at"),
}

def ingest(directory: Path, dsn: str):
    expected = {}
    # Validate all headers and row lengths before opening the transaction.
    for table, columns in COLUMNS.items():
        with (directory / f"{table}.csv").open(encoding="utf-8-sig", newline="") as file:
            reader = csv.reader(file)
            if tuple(next(reader, [])) != columns:
                raise ValueError(f"{table}.csv: expected columns {columns}")
            count = 0
            for row in reader:
                if len(row) != len(columns):
                    raise ValueError(f"{table}.csv: malformed row")
                count += 1
            expected[table] = count
    counts = {}
    with psycopg.connect(dsn, connect_timeout=10) as conn:
        with conn.cursor() as cur:
            cur.execute("LOCK TABLE source_data.users, source_data.vehicles, source_data.rides, source_data.payments, source_data.ratings IN SHARE ROW EXCLUSIVE MODE")
            for table, columns in COLUMNS.items():
                target = sql.Identifier("source_data", table)
                cur.execute(sql.SQL("SELECT count(*) FROM {}").format(target))
                if cur.fetchone()[0]:
                    raise ValueError("Source tables must be empty; no existing rows were overwritten.")
                statement = sql.SQL("COPY {} ({}) FROM STDIN WITH (FORMAT CSV, HEADER TRUE)").format(
                    target, sql.SQL(",").join(map(sql.Identifier, columns)))
                # Streaming COPY preserves CSV nulls, quoted commas and original identifiers.
                with (directory / f"{table}.csv").open(encoding="utf-8-sig", newline="") as file:
                    with cur.copy(statement) as copy:
                        while chunk := file.read(65536):
                            copy.write(chunk)
                cur.execute(sql.SQL("SELECT count(*) FROM {}").format(target))
                counts[table] = cur.fetchone()[0]
                if counts[table] != expected[table]:
                    raise ValueError(f"{table}: row count mismatch")
    return counts

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    dsn = os.environ.get("INGEST_DATABASE_URL")
    if not dsn:
        parser.error("Set INGEST_DATABASE_URL privately using an authorized import role.")
    try:
        print(ingest(args.directory, dsn))
    except psycopg.Error as exc:
        # PostgreSQL error details can contain source rows; do not print them.
        parser.exit(1, f"Import failed and was rolled back (SQLSTATE {exc.sqlstate}).\n")

if __name__ == "__main__":
    main()
