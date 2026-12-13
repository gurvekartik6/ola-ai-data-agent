# DataHelm AI

Agentic ride-hailing analytics and dataset quality inspection.

**Author:** Kartik Gurve

## Architecture

Streamlit frontend → FastAPI → account/session and conversation services → dedicated workspace database role.
Analytics requests use LangGraph, Gemini, validated SQL and an independent read-only PostgreSQL role. The workspace role cannot access raw source datasets. Conversation history is account-scoped; the underlying analytics dataset is shared among authorized accounts.

## Setup with Neon

Use Python 3.11 or 3.12 (latest available patch release).

1. From the repository root, create and activate a virtual environment.
2. Run `python -m pip install -r backend/requirements.txt -r frontend/requirements.txt`.
3. Copy `backend/.env.example` to `backend/.env` if it does not exist. Preserve your existing Gemini and analytics configuration.
4. In the Neon console, select database datahelmai_db and role datahelm_app; put its TLS connection URI in DATABASE_URL. Select role datahelm_workspace and put its separate URI in WORKSPACE_DATABASE_URL. Both roles and the workspace schema have been created on the existing Neon branch.
5. Set GOOGLE_API_KEY and GEMINI_MODEL. Set SESSION_HOURS as desired (default 12). For production set APP_ENV=production, DEBUG=false and a strong private REGISTRATION_CODE; authorized registrants enter this code. Open registration is for local testing only.
6. Configure SMTP_HOST, SMTP_PORT (STARTTLS, usually 587), SMTP_USER, SMTP_PASSWORD and SMTP_FROM for recovery emails.
7. Terminal one, from backend: `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.
8. Terminal two, from frontend: `python -m streamlit run streamlit_app.py`.
9. Open http://localhost:8501; Register, then Sign in with your email and password.

APP_TOKEN is obsolete and is not accepted for authentication. Passwords use Argon2id, session and reset tokens are hashed, sessions expire, and resetting a password revokes all sessions. Password recovery codes are emailed and expire after 15 minutes. No credentials are printed or committed. Recovery delivery is not verified until SMTP is configured and tested.

## Dataset

See datasets/README.md for importing the original 61,073 records into the source_data schema. The restricted analytics views exclude direct identifiers and precise coordinates. The last verified hosted source tables were empty; run the authorized private importer to populate them.

## Verification

From backend run `python -m pytest -q`. From frontend run `python -m pytest -q`. Start both services, create a test account, then from backend run `python -m scripts.smoke --email YOUR_ACCOUNT_EMAIL --with-gemini` (password prompted). The CI workflow checks both Python applications.

## Windows troubleshooting

WinError 10054 in _ProactorBasePipeTransport._call_connection_lost indicates a connection reset by a peer. It may occur during browser refresh, reload, server shutdown or network interruption; the traceback alone does not identify the peer. Run without --reload to isolate restarts, update Python to a maintained patch release and reinstall requirements in the active environment. The frontend handles HTTP connection failures with a visible error. The application does not suppress asyncio exceptions or globally change the Windows event-loop policy. Streamlit uses width="stretch" rather than deprecated use_container_width.

## Production constraints

Use TLS, trusted/private backend networking, request size limits and reverse-proxy rate limits. Registration is invite-gated in production; no claim of email ownership verification at signup. The API has database-backed request throttles, but further abuse and load testing is necessary. Session revocation is server-side; browser reconnect may require signing in again. History persists after sign-out, but prior questions are not included in the LLM prompt. SMTP delivery, live browser flows, CI and full security review remain unverified.
