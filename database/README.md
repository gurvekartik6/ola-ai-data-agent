# Database setup

Neon database datahelmai_db contains the original initial public schema plus the additive 004_original_dataset_schema.sql migration. No existing tables were dropped.

- source_data: five original CSV-shaped private tables (48 fields total).
- analytics: five privacy-filtered views used by the API.
- datahelm_app: restricted LOGIN; inherits datahelm_reader.

Verified on Neon: the restricted login can read the five analytics views and has no USAGE on source_data. The views exclude direct identity fields, comments, payment transaction IDs and exact coordinates. Configure the restricted connection URI privately with TLS. Do not use an owner URI for the AI agent.

The source files contain 61,073 rows; the new Neon source tables currently contain zero. Import using the private procedure in ../datasets/README.md. Local Docker initialization also creates the old demonstration tables, which are no longer queried by the application. Do not run local-only seed and reader scripts on Neon.
