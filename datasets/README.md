# Dataset import contract

Place your authorized original CSV files outside Git tracking. The importer expects these canonical headers, in this order:

- users.csv: id,name,created_at
- vehicles.csv: id,category
- rides.csv: id,user_id,vehicle_id,distance_km,status,started_at
- payments.csv: id,ride_id,amount,status
- ratings.csv: id,ride_id,score

Original source headers have not been recovered; map them to the canonical schema before importing. Dates must be valid PostgreSQL timestamps. Ride status: completed/cancelled/pending. Payment status: paid/pending/failed. Ratings: integer 1–5. Distances and amounts must be nonnegative.

Set INGEST_DATABASE_URL in a private shell with an authorized import role, then from backend run:

    python -m scripts.ingest ../datasets/private

All inserts run in one transaction; existing records are not overwritten. No real dataset files have been recovered or imported.
