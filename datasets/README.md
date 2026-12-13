# Original source dataset

The five uploaded CSVs were inspected: users 10,000; vehicles 3,000; rides 20,000; payments 16,073; ratings 12,000. Total 61,073 records. No duplicate primary identifiers or orphaned foreign keys were detected.

The exact original headers are defined in backend/scripts/ingest.py and database/004_original_dataset_schema.sql. Do not rename or transform the files. Place them in datasets/private/ (ignored by Git). They include potentially personal details and must never be committed to this public repository.

Use the owner or an explicitly authorized import connection only for this one-time import; never use it for the analytics app. Set INGEST_DATABASE_URL privately and run from backend:

    python -m scripts.ingest ../datasets/private

The transaction streams all five files, verifies row counts, and rejects imports into nonempty tables. The analytics role reads only views excluding names, emails, phones, plates, comments, transaction IDs and precise coordinates. Original timestamps are stored as timezone-naive because the source specifies no timezone.

The source schema is installed on Neon. The actual CSV upload has not yet been run against Neon.
