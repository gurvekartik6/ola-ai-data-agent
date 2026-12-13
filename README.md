# DataHelm AI

**Universal agentic CSV intelligence platform**  
Author: Kartik Gurve

Upload a CSV from any business or research domain, discover its schema automatically, inspect missing values, ask questions in natural language and export the resulting analysis. There is no built-in business dataset or fixed domain schema. Users retain their own private datasets and conversations.

## Architecture

Streamlit → FastAPI → authenticated account workspace → PostgreSQL/Neon chunk storage.

CSV upload → UTF-8 parser → normalized headers + inferred column types → bounded chunks + full-file metadata → account-owned dataset.

Question → LangGraph supervisor → Gemini SQL generation or deterministic data profile → isolated temporary SQLite database containing all chunks of the selected dataset → read-only query authorizer → bounded result table + chart → saved conversation.

Gemini receives the user's question, normalized/original column headings and inferred types, and up to four prior question/SQL turns. It may also receive result-column names and numeric-type classifications when selecting a chart. The application does not send CSV records or query result rows to Gemini. Avoid putting confidential details in headings or questions. The provider is not trained on uploads by this application.

## Supported input and limits

| Property | Limit |
| --- | --- |
| Format | UTF-8 CSV, with optional BOM and required header row |
| Separators | Comma, semicolon, tab or pipe (select on upload) |
| File size | 20,000,000 bytes |
| Data records | 100,000 per file |
| Columns | 100 |
| Total cells | 2,000,000 per file |
| Cell length | 4,000 characters |
| Column heading length | 150 characters |
| Chunk | Up to 1,000 records and about 512 KB of JSON |
| Workspace | 10 datasets and 60 MB of original CSV input |
| Displayed results | 200 rows or 1 MB; full input is still queried |
| SQLite query runtime | 5-second progress-handler deadline |

Quoted separators, quoted multiline values, duplicate/blank headings, leading-zero identifiers and missing cells are supported. Headers are normalized to safe, unique SQL identifiers while originals are retained. Simple integers and decimals are inferred across all accepted records; mixed values, dates, complex numbers and leading-zero identifiers remain text. Empty/whitespace-only values become NULL. Blank physical records are skipped. Malformed, oversized or over-limit files are rejected atomically, not silently truncated. The limits are deliberate for this deployment tier, not a claim of unlimited CSV support.

## Local setup

1. Use Python 3.11 or 3.12. Create and activate a virtual environment.
2. From the repository root run `python -m pip install -r backend/requirements.txt -r frontend/requirements.txt`.
3. Copy `backend/.env.example` to `backend/.env` only if needed. Keep the existing `WORKSPACE_DATABASE_URL` for the restricted Neon role `datahelm_workspace` in database `datahelmai_db`. Remove the obsolete `DATABASE_URL` and `APP_TOKEN` entries. No owner credential is needed at runtime.
4. Configure `GOOGLE_API_KEY` and `GEMINI_MODEL`. Configure SMTP if password recovery is required.
5. The existing Neon branch has the account schema and CSV chunk schema applied. For a fresh database, provision a restricted non-owner, non-BYPASSRLS workspace login and apply the two migrations in database/README.md using an authorized administrator.
6. From backend run `python -m scripts.check_database`, then `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.
7. From frontend run `python -m streamlit run streamlit_app.py` in another terminal.
8. Open http://localhost:8501, register or sign in, then open Datasets.

## End-to-end workflow

- Upload a CSV and select its delimiter. The app reports detected columns, row counts, chunks, missing values and a ten-record preview.
- Overview shows your real dataset count, total records, chunks, conversations and storage usage.
- In AI analyst, select a dataset, create a conversation and ask for counts, totals, averages, comparisons or trends. Queries operate across all chunks rather than only a sample.
- Review SQL, output rows and the suggested chart. Export the analysis as JSON.
- In Data quality, inspect deterministic missing-value counts and inferred types.
- Sign out and back in to retrieve your dataset-specific history. Deleting your dataset through the explicit confirmation also deletes its chunks and linked conversations.

## Security and deployment

Argon2id password hashes, hashed opaque session/recovery tokens, 12-hour default sessions, server-side revocation, database-backed authentication and analysis throttling, account-scoped source lookup, PostgreSQL row-level security on dataset/chunk tables, composite ownership foreign keys, parameterized persistence, temporary per-query SQLite database and SQLite authorizer. The generated query cannot access the main Neon database. File rows are never sent to Gemini by the application. Uploads are stored in the user's workspace and temporary analysis files are cleaned up on normal completion.

For production use HTTPS, private backend networking, reverse-proxy body-size and rate limits, a restricted workspace role, a strong private registration code, current dependencies, storage monitoring, backups, retention policies and concurrency/load testing. The browser may require sign-in after reconnect. No external connectors, Excel support, automatic business-system synchronization or ETL mutation are included. CSVs are snapshots, not live streams. Deployment and full end-to-end browser/Gemini testing remain to be verified.

## Verification

- Backend: `python -m pytest -q`
- Frontend: `python -m pytest -q`
- Connection: `python -m scripts.check_database` (add `--direct` for a direct Neon diagnostic)
- Live checks: `python -m scripts.smoke --email YOUR_ACCOUNT_EMAIL --with-gemini` (password entered privately)
- CI: .github/workflows/ci.yml

The core parser/SQLite engine has been tested locally with multi-chunk aggregation, dynamic headings, missing values, result caps and denied SQL. The original demonstration files were used only for local verification, not imported or committed. No fixed dataset is required.

## Project direction

CSV-only, domain-independent, account-owned data intelligence. Never add a required ride-hailing schema or hardcoded business metrics. The earlier fixed-schema implementation is superseded; historical versions remain in Git history.
