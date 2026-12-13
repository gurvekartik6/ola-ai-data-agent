# DataHelm AI

Agentic ride-hailing analytics and controlled CSV data-quality profiling.

**Author:** Kartik Gurve

## Architecture

Browser → FastAPI authentication → LangGraph supervisor → SQL analyst or ETL guidance.
The SQL analyst uses Gemini to generate SQL, validates its AST, and executes it using a dedicated PostgreSQL read-only role. CSV profiling is deterministic and does not execute model-generated code.

## Local setup

Requirements: Python 3.12, Docker Compose, a Gemini API key and an available Gemini model identifier.

1. Set `DATAHELM_READER_PASSWORD` in your shell to a unique local development password, then run `docker compose up -d db` from the repository root.
2. Enter `backend`, create a virtual environment, activate it, and run `python -m pip install -r requirements.txt`.
3. Copy `.env.example` to `.env`. Set DATABASE_URL (with the local reader password, URL-encoded), GOOGLE_API_KEY, GEMINI_MODEL and APP_TOKEN (generate a random token using `python -c "import secrets; print(secrets.token_urlsafe(32))"`).
4. Run `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.
5. Open http://127.0.0.1:8000, enter the application token, and ask "What is the total paid revenue?" or upload a UTF-8 CSV.

The local database contains synthetic demonstration data. The example paid revenue is 400.

## API

- GET /api/live — process liveness.
- GET /api/ready — database readiness.
- POST /api/analyze — JSON question, bearer token required.
- POST /api/profile — multipart CSV file, bearer token required.

## Verification

From backend run `python -m pytest -q` and `python -m compileall -q app config`. From the root run `node --check frontend/app.js`. CI runs these checks on push.

## Security and deployment

Local database passwords are demonstration-only. For a hosted installation provision an independent database administrator and restricted reader role with unique credentials; do not reuse the local SQL role password. Set production environment, a strong application token, TLS, request size limits, rate limits and network restrictions at the reverse proxy. Do not expose this single-token workspace to multiple tenants. SQL is restricted and bounded but should receive an independent security review before use with sensitive records.

## Release status

The core source is implemented; live Gemini, PostgreSQL and browser end-to-end verification are pending. The CSV agent profiles data but does not persist transformed datasets. Multi-user identity, persistent chat history, advanced ETL, dependency locking, deployment and security review are not implemented. No production-readiness claim is made.

## Hosted Neon database

The schema has been installed on `datahelmai_db`. See [database setup](database/README.md). Configure the hosted connection privately after provisioning a restricted login; live application connectivity remains unverified.
