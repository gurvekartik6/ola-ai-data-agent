# DataHelm AI

**Universal agentic CSV intelligence platform**  
Author: Kartik Gurve

Upload a CSV from any business or research domain, discover its schema automatically, inspect missing values, ask questions in natural language and export the resulting analysis. There is no built-in business dataset or fixed domain schema. Users retain their own private datasets and conversations.

## Architecture

Streamlit → FastAPI → authenticated account workspace → PostgreSQL/Neon chunk storage.

CSV upload → UTF-8 parser → normalized headers + inferred column types → bounded chunks + full-file metadata → account-owned dataset.

Question → LangGraph supervisor → validated JSON query plan or built-in planner → reusable private SQLite materialization containing all chunks of the selected dataset → read-only query authorizer → structured result cards + table + chart → saved conversation.

The configured model receives the question, column headings/types and up to four prior question/SQL turns, never raw CSV records or query result rows. Chart selection and evidence summaries run locally. Built-in mode makes no model requests. Never put confidential details in prompts or headings. External provider privacy terms and eligibility restrictions still apply.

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
4. Built-in analytics is the default (`AI_PROVIDER=builtin`). An optional local Ollama adapter uses `AI_PROVIDER=ollama` and `LOCAL_MODEL` for a model already installed on the same host. Configure SMTP if password recovery is required.
5. The existing Neon branch has the account schema and CSV chunk schema applied. For a fresh database, provision a restricted non-owner, non-BYPASSRLS workspace login and apply the two migrations in database/README.md using an authorized administrator.
6. From backend run `python -m scripts.check_database`, then `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.
7. From frontend run `python -m streamlit run streamlit_app.py` in another terminal.
8. Open http://localhost:8501, register or sign in, then open Datasets.

## End-to-end workflow

- Upload a CSV and select its delimiter. The app reports detected columns, row counts, chunks, missing values and a ten-record preview.
- Overview shows your real dataset count, total records, chunks, conversations and storage usage.
- Open New chat, select a dataset and enter a question or click a starter. The first question creates a conversation automatically. Search previous chats in the sidebar; rename or delete a chat through Manage chat. Built-in mode supports counts, previews, profiles, single-column aggregates and explicit read-only SELECT queries. Broader natural-language analysis requires a suitable local model. Queries operate across all chunks rather than only a sample. The chat shell loads session, conversation and dataset metadata in one request; only the latest 12 conversation messages load initially, with older messages available on demand.
- Review structured findings, output rows, charts and an expandable SQL methodology. Export a text report or JSON data. Loading indicators reflect requests in progress and completion/error, not invented percentage estimates.
- In Data quality, inspect deterministic missing-value counts and inferred types.
- Sign out and back in to retrieve your dataset-specific history. Deleting your dataset through the explicit confirmation also deletes its chunks and linked conversations.

## Analysis modes and model eligibility

The built-in planner is deterministic, not an LLM; it rejects unsupported questions. Local-model mode uses the fixed loopback Ollama API and a validated JSON plan. The legacy Gemini adapter remains for eligible professional deployments only: Google requires adult API users and prohibits API clients directed at or likely to be accessed by minors. Free-tier submissions may be used to improve Google products; do not submit confidential or personal information. See https://ai.google.dev/gemini-api/terms. No external provider is enabled by default. Local-model availability and hardware requirements vary.

## Security and deployment

Argon2id password hashes, hashed opaque session/recovery tokens, 12-hour default sessions, server-side revocation, database-backed authentication and analysis throttling, account-scoped source lookup, PostgreSQL row-level security on dataset/chunk tables, composite ownership foreign keys, parameterized persistence, account-keyed bounded SQLite cache, read-only connections and SQLite authorizer. The generated query cannot access the main Neon database. File rows are never sent to the model by the application. Uploads are stored in the user's workspace and cache files are private to each backend process and cleaned up on normal process exit. The cache holds up to 8 datasets and 256 MiB of completed files, with a 64 MiB limit per materialization, 4 concurrent analysis leases, and opportunistic expiry after 30 minutes idle. Dataset deletion invalidates the local cache. Each query rechecks ownership; restarts, eviction and separate workers may require a cold materialization.

For production use HTTPS, private backend networking, reverse-proxy body-size and rate limits, a restricted workspace role, a strong private registration code, current dependencies, storage monitoring, backups, retention policies and concurrency/load testing. The browser may require sign-in after reconnect. No external connectors, Excel support, automatic business-system synchronization or ETL mutation are included. CSVs are snapshots, not live streams. Deployment and full end-to-end browser/model testing remain to be verified.

## Verification

- Backend: `python -m compileall -q app config scripts`
- Frontend: `python -m compileall -q .`
- Connection: `python -m scripts.check_database` (add `--direct` for a direct Neon diagnostic)
- Build validation: .github/workflows/ci.yml (dependency installation, compilation, imports and an inline synthetic cache verification; no test files or pytest are shipped).
- Live validation: sign in, upload a CSV, ask two SQL questions in the same dataset and inspect the results. The first SQL question prepares the cache; subsequent questions reuse it while retained.

No fixed dataset is required. Previously tracked sample CSVs and test suites have been removed from the active branch. Git history is retained; historical copies may still exist.

## Project direction

CSV-only, domain-independent, account-owned data intelligence. Never add a required ride-hailing schema or hardcoded business metrics. The earlier fixed-schema implementation is superseded; historical versions remain in Git history.

### Diagnose slow responses

The backend reuses up to four PostgreSQL connections per process. Each checkout still validates authorization and applies transaction-local settings. No account permissions are cached. The Uvicorn terminal logs `request_timing`, `workspace_db`, `planner_timing`, `sql_timing` and `analysis_timing` in milliseconds. These contain timing and route metadata, not credentials, questions, SQL or CSV contents. Compare a built-in count, a profile, and a repeated count to distinguish network, model and cache costs. Local SQLite benchmarks exclude network, model and frontend latency.
