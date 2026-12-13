"""HTTP boundary for authenticated analytics and CSV processing."""
import logging
from typing import Annotated
from uuid import UUID
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from psycopg import Error as DatabaseError
from pydantic import BaseModel, Field
from app.auth.router import router as auth_router, current_user
from app.auth.database import workspace_connect
from app.workspace import router as workspace_router, require_conversation, save_result
from app.database import connect, read_query
from app.llm import generate
from app.agents.data_agent import run_agent
from app.agents.etl_analyst import profile_csv, MAX_BYTES

log = logging.getLogger(__name__)
app = FastAPI(title="DataHelm AI", version="0.1.0")

app.include_router(auth_router)
app.include_router(workspace_router)
User = Annotated[dict, Depends(current_user)]

@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    # Never echo submitted passwords, recovery codes or bearer credentials.
    return JSONResponse(status_code=422, content={"detail": "Invalid request. Check the required fields and their lengths."})

@app.exception_handler(DatabaseError)
async def database_error(request, exc):
    log.warning("Database operation failed: type=%s SQLSTATE=%s", type(exc).__name__, exc.sqlstate or "unavailable")
    return JSONResponse(status_code=503, content={"detail": "Database temporarily unavailable."})

class Question(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    conversation_id: UUID

@app.get("/api/live")
def live():
    return {"status": "ok"}

@app.get("/api/ready")
def ready():
    checks = {}
    for name, connection, query in (
        ("analytics", connect, "SELECT 1 FROM analytics.rides LIMIT 1"),
        ("workspace", workspace_connect, "SELECT 1 FROM workspace.accounts LIMIT 1"),
    ):
        try:
            with connection() as conn:
                conn.execute(query)
            checks[name] = "ready"
        except Exception as exc:
            log.warning("Database readiness check failed: component=%s type=%s SQLSTATE=%s",
                        name, type(exc).__name__, getattr(exc, "sqlstate", None) or "unavailable")
            checks[name] = "unavailable"
    healthy = all(value == "ready" for value in checks.values())
    return JSONResponse(status_code=200 if healthy else 503,
                        content={"status": "ready" if healthy else "unavailable", "checks": checks})


@app.post("/api/analyze")
def analyze(body: Question, user: User):
    with workspace_connect() as conn:
        require_conversation(conn, body.conversation_id, user["id"])
    try:
        result = run_agent(body.question)
        save_result(body.conversation_id, user["id"], body.question, result)
        return result
    except ValueError:
        raise HTTPException(422, "Request or generated query did not pass validation.")
    except Exception:
        log.warning("Analysis failed")
        raise HTTPException(502, "Analysis unavailable; check database and AI configuration.")

@app.post("/api/profile", dependencies=[Depends(current_user)])
def profile(file: Annotated[UploadFile, File()]):
    try:
        return profile_csv(file.file.read(MAX_BYTES + 1))
    except (ValueError, UnicodeError):
        raise HTTPException(422, "Invalid CSV or upload limit exceeded.")
    finally:
        file.file.close()


@app.get("/api/session")
def session(user: User):
    return {"authenticated": True, "user": user}

@app.get("/api/dashboard", dependencies=[Depends(current_user)])
def dashboard():
    try:
        metrics = read_query("""
            SELECT (SELECT count(*) FROM rides) AS rides,
                   (SELECT count(*) FROM rides WHERE status='completed') AS completed,
                   (SELECT coalesce(sum(amount),0) FROM payments WHERE payment_status='completed') AS revenue,
                   (SELECT round(avg(rating),2) FROM ratings) AS rating
        """)[0]
        metrics["by_status"] = read_query("SELECT status, count(*) AS rides FROM rides GROUP BY status ORDER BY status")
        return metrics
    except Exception:
        log.warning("Dashboard query failed")
        raise HTTPException(503, "Analytics database unavailable.")

@app.post("/api/ai/check", dependencies=[Depends(current_user)])
def ai_check():
    # The probe sends no application records or user information.
    try:
        result = generate("Return exactly DATAHELM_OK.", "Connection check")
        if result.strip() != "DATAHELM_OK":
            raise RuntimeError("Unexpected probe response")
        return {"status": "ok"}
    except Exception:
        log.warning("Gemini connectivity check failed")
        raise HTTPException(502, "Gemini probe failed; verify model and API configuration.")
