# DataHelm AI

Agentic data analytics and controlled dataset quality inspection for ride-hailing operations.

**Author:** Kartik Gurve

## Architecture

Streamlit UI → authenticated FastAPI API → LangGraph supervisor → SQL analyst / ETL guidance.
Gemini generates SQL; SQLGlot validates the AST before bounded read-only PostgreSQL execution. CSV profiling is deterministic. The browser never receives PostgreSQL or Gemini credentials.

## Local or Neon setup

Python 3.12 is recommended. From the repository root:

1. Create and activate a virtual environment.
2. Install `python -m pip install -r backend/requirements.txt -r frontend/requirements.txt`.
3. Copy `backend/.env.example` to `backend/.env`. Configure DATABASE_URL, GOOGLE_API_KEY, GEMINI_MODEL and APP_TOKEN privately. Generate a workspace token with `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
4. For Neon, use the restricted `datahelm_app` login and TLS; obtain the URI from your Neon dashboard. The schema is installed on datahelmai_db. For local development instead, set DATAHELM_READER_PASSWORD and run `docker compose up -d db`; update DATABASE_URL to match the local reader password. Import the original dataset to populate the new source tables. An existing Docker volume does not rerun initialization scripts; apply database/004_original_dataset_schema.sql once as the database administrator.
5. In terminal one, run `cd backend` and `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.
6. In terminal two, run `cd frontend` and `python -m streamlit run streamlit_app.py`.
7. Open http://localhost:8501. Sign in with APP_TOKEN, explore the overview, ask an analytics question, profile CSV data, or run the Gemini connectivity probe.

Set DATAHELM_API_URL in the frontend environment when the API uses a different address.

## Dataset ingestion

See [dataset contract](datasets/README.md). The importer requires an authorized write connection separately from the AI reader. The actual five CSVs have been inspected (61,073 records) and the source-aligned schema is installed on Neon. The raw CSVs are not in this public repository. Import them using the private dataset contract. The analytics views currently contain no records until import succeeds. The older public demo tables are retained but are no longer queried.

## Tests

From backend run `python -m pytest -q`. CI checks backend and frontend Python compilation and tests. With the backend running and credentials configured, run `python -m scripts.smoke --with-gemini` from backend to verify the live API, authentication, Neon dashboard and Gemini. Omit `--with-gemini` for a database-only smoke test.

## Security

Use TLS and a private backend network in hosted environments; apply authentication rate limits, request body limits, and separate ingestion privileges. Do not upload sensitive data without authorization. Workspace access uses a single shared token, not individual user accounts. Rotate tokens and keep environment files private. Independent security review and runtime tests remain necessary before production use.

## Verified status

Neon schema and actual restricted login SQL access verified. The Streamlit UI, API, source-aligned bulk CSV importer and Gemini connectivity probe are implemented but live runtime checks, actual dataset ingestion, individual user identity and deployment remain unverified or unimplemented. No production-readiness claim is made.
