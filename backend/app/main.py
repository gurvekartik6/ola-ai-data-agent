"""Universal CSV intelligence API. No domain-specific database is required."""
import logging
from contextlib import asynccontextmanager
from time import perf_counter
from typing import Annotated
from uuid import UUID
from fastapi import FastAPI,Depends,HTTPException,Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from psycopg import Error as DatabaseError
from pydantic import BaseModel,Field
from app.auth.router import router as auth_router,current_user,rate_limit
from app.auth.database import workspace_connect,close_pool
from app.csv_router import router as csv_router
from app.csv_store import list_datasets,scoped,dataset_summaries
from app.workspace import router as workspace_router,context_for,save_result
from app.agents.data_agent import run_agent
from app.llm import generate
from config.settings import get_settings

log=logging.getLogger(__name__)
@asynccontextmanager
async def lifespan(app):
    try:
        yield
    finally:
        close_pool()

app=FastAPI(title="DataHelm AI",version="1.0.0",lifespan=lifespan)
timing_log=logging.getLogger("uvicorn.error")

@app.middleware("http")
async def request_timing(request:Request,call_next):
    start=perf_counter()
    response=await call_next(request)
    elapsed=(perf_counter()-start)*1000
    response.headers["X-Response-Time-Ms"]=f"{elapsed:.1f}"
    route=request.scope.get("route")
    timing_log.info("request_timing method=%s route=%s status=%s elapsed_ms=%.1f",
                    request.method,getattr(route,"path","unmatched"),response.status_code,elapsed)
    return response

app.include_router(auth_router)
app.include_router(csv_router)
app.include_router(workspace_router)
User=Annotated[dict,Depends(current_user)]

@app.middleware("http")
async def limit_upload(request:Request,call_next):
    if request.method=="POST" and request.url.path=="/api/datasets":
        try:
            length=int(request.headers.get("content-length","0"))
        except ValueError:
            return JSONResponse(status_code=400,content={"detail":"Invalid Content-Length."})
        if length>21_000_000:
            return JSONResponse(status_code=413,content={"detail":"Upload exceeds 20 MB."})
    return await call_next(request)

@app.exception_handler(RequestValidationError)
async def invalid_request(request,exc):
    return JSONResponse(status_code=422,content={"detail":"Invalid request. Check required fields and limits."})

@app.exception_handler(DatabaseError)
async def database_error(request,exc):
    log.warning("Database operation failed: type=%s SQLSTATE=%s",type(exc).__name__,exc.sqlstate or "unavailable")
    return JSONResponse(status_code=503,content={"detail":"Database temporarily unavailable."})

class Question(BaseModel):
    question:str=Field(min_length=1,max_length=2000)
    conversation_id:UUID

@app.get("/api/live")
def live():
    return {"status":"ok"}

@app.get("/api/ready")
def ready():
    try:
        with workspace_connect() as conn:
            conn.execute("SELECT 1 FROM workspace.accounts LIMIT 1")
            conn.execute("SELECT 1 FROM workspace.csv_datasets LIMIT 1")
            conn.execute("SELECT 1 FROM workspace.csv_chunks LIMIT 1")
        return {"status":"ready","checks":{"workspace":"ready","csv_storage":"ready"}}
    except Exception as exc:
        log.warning("Workspace readiness failed: type=%s SQLSTATE=%s",type(exc).__name__,getattr(exc,"sqlstate",None) or "unavailable")
        return JSONResponse(status_code=503,content={"status":"unavailable","checks":{"workspace":"unavailable"}})

@app.get("/api/session")
def session(user:User):
    return {"authenticated":True,"user":user}

@app.get("/api/dashboard")
def dashboard(user:User):
    sources=list_datasets(user["id"])
    with scoped(user["id"]) as conn:
        count=conn.execute("SELECT count(*) AS n FROM workspace.conversations WHERE account_id=%s AND dataset_id IS NOT NULL",(user["id"],)).fetchone()["n"]
    return {"datasets":len(sources),"rows":sum(s["row_count"] for s in sources),
            "chunks":sum(s["chunk_count"] for s in sources),"bytes":sum(s["byte_count"] for s in sources),
            "conversations":count,"recent":sources}

@app.post("/api/analyze")
def analyze(body:Question,user:User):
    if not body.question.strip():
        raise HTTPException(422,"Enter an analytical question.")
    started=perf_counter()
    rate_limit("analysis:"+str(user["id"]),30)
    dataset,history=context_for(user["id"],body.conversation_id,include_history=get_settings().ai_provider!="builtin")
    context_done=perf_counter()
    try:
        result=run_agent(body.question.strip(),user["id"],dataset,history)
        agent_done=perf_counter()
        save_result(body.conversation_id,user["id"],body.question.strip(),result)
        saved=perf_counter()
        timing_log.info("analysis_timing context_ms=%.1f agent_ms=%.1f save_ms=%.1f total_ms=%.1f",
                        (context_done-started)*1000,(agent_done-context_done)*1000,
                        (saved-agent_done)*1000,(saved-started)*1000)
        return result
    except HTTPException:
        raise
    except DatabaseError:
        raise
    except ValueError:
        raise HTTPException(422,"Analysis could not be completed. Check your question, dataset columns and active analysis mode.")
    except Exception as exc:
        log.warning("Analysis failed: type=%s",type(exc).__name__)
        raise HTTPException(502,"Analysis unavailable. Check the configured analysis engine or try again.")

def model_config():
    s=get_settings()
    return {"provider":s.ai_provider,"model":s.local_model if s.ai_provider=="ollama" else s.gemini_model if s.ai_provider=="gemini" else None}

@app.get("/api/ai/config",dependencies=[Depends(current_user)])
def ai_config():
    return model_config()

@app.get("/api/workspace/bootstrap")
def bootstrap(user:User):
    """One authenticated round trip for the workspace shell and chat metadata."""
    with scoped(user["id"]) as conn:
        datasets=dataset_summaries(conn,user["id"])
        history=conn.execute("""SELECT id,title,dataset_id,created_at FROM workspace.conversations
            WHERE account_id=%s AND dataset_id IS NOT NULL ORDER BY created_at DESC LIMIT 100""",(user["id"],)).fetchall()
    return {"user":user,"datasets":datasets,"conversations":history,"config":model_config()}

@app.post("/api/ai/check",dependencies=[Depends(current_user)])
def ai_check():
    if get_settings().ai_provider=="builtin":
        return {"status":"ok"}
    try:
        if generate("Return exactly DATAHELM_OK.","Connection check").strip()!="DATAHELM_OK":
            raise RuntimeError("Unexpected probe response.")
        return {"status":"ok"}
    except Exception:
        raise HTTPException(502,"Model probe failed; verify the configured provider.")
