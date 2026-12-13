# Workspace database

DataHelm AI stores accounts, sessions, password recovery, conversation history, CSV metadata and CSV chunks in PostgreSQL. The analysis engine uses isolated temporary SQLite databases rather than generated SQL against Neon.

## Fresh database

Create a non-owner login called datahelm_workspace with no administrative privileges or BYPASSRLS, and connect as an authorized administrator to apply, once and in this order:

1. 005_workspace_auth.sql
2. 007_csv_workspace.sql

Grant the application role USAGE on workspace and the required SELECT/INSERT/UPDATE/DELETE privileges on accounts, sessions, password_resets, conversations, messages and rate_limits. The CSV migration grants access to the CSV tables. Do not grant schema CREATE or broad administrative privileges to the app. Configure TLS and the private WORKSPACE_DATABASE_URL.

## Existing Neon database

The existing datahelmai_db branch already has both migrations applied. The old demonstration and source-data tables contained zero records and were removed, together with the old analytics views. Existing accounts and sessions were preserved. The previous experimental source catalog tables are unused by the new application.

- workspace.csv_datasets: per-account metadata and limits.
- workspace.csv_chunks: ordered JSON arrays, with account/dataset ownership FK.
- workspace.conversations: dataset-scoped threads.
- workspace.messages: saved question/results.

The CSV tables use forced RLS and transaction-local datahelm.account_id. Runtime code never connects as an administrator or runs generated SQL against PostgreSQL. Do not reapply migrations blindly to an existing database.

No original CSV data is preloaded or published. Uploaded data is removed only through an explicit authorized deletion in the workspace; the associated CSV chunks and dataset-linked conversations cascade on deletion.
