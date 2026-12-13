"""HTTP boundary for authenticated analytics and CSV processing."""
import logging
import secrets
from typing import Annotated
from fastapi import FastAPI, Depends, HTTPException, Header, UploadFile, File
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from pathlib import Path
from config.settings import get_settings
from app.database import connect
from app.agents.data_agent import run_agent
from app.agents.etl_analyst import profile_csv, MAX_BYTES

log = logging.getLogger(__name__)
app = FastAPI(title="DataHelm AI", version="0.1.0")

def authorize(authorization: Annotated[str | None, Header()] = None):
    token = get_settings().app_token
    if not token:
        raise HTTPException(503, "Application token is not configured.")
    expected = "Bearer " + token.get_secret_value()
    if not secrets.compare_digest((authorization or "").encode(), expected.encode()):
        raise HTTPException(401, "Authentication required.")

class Question(BaseModel):
    question: str = Field(min_length=1, max_length=2000)

@app.get("/api/live")
def live():
    return {"status": "ok"}

@app.get("/api/ready")
def ready():
    try:
        with connect() as conn:
            conn.execute("SELECT 1")
        return {"status": "ready"}
    except Exception:
        log.warning("Database readiness check failed")
        raise HTTPException(503, "Database unavailable.")

@app.post("/api/analyze", dependencies=[Depends(authorize)])
def analyze(body: Question):
    try:
        return run_agent(body.question)
    except ValueError:
        raise HTTPException(422, "Request or generated query did not pass validation.")
    except Exception:
        log.warning("Analysis failed")
        raise HTTPException(502, "Analysis unavailable; check database and AI configuration.")

@app.post("/api/profile", dependencies=[Depends(authorize)])
def profile(file: Annotated[UploadFile, File()]):
    try:
        return profile_csv(file.file.read(MAX_BYTES + 1))
    except (ValueError, UnicodeError):
        raise HTTPException(422, "Invalid CSV or upload limit exceeded.")
    finally:
        file.file.close()

# Serve the UI on the same origin; no cross-origin credential sharing needed.
frontend = Path(__file__).resolve().parents[2] / "frontend"
if frontend.is_dir():
    app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
