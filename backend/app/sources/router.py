"""Source APIs. Credentials and uploaded records are never returned by the catalog."""
from typing import Annotated, Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field, SecretStr
from app.auth.router import current_user
from app.sources.store import get_source,list_sources,create_source,record_refresh,sync_history
from app.sources.postgres import encrypt,discover,query_postgres
from app.sources.files import parse_file,profile,transform,query_file,MAX_BYTES

router = APIRouter(prefix="/api/sources",tags=["Data sources"])
User = Annotated[dict,Depends(current_user)]

class PostgresSource(BaseModel):
    name: str = Field(min_length=1,max_length=100)
    host: str = Field(min_length=1,max_length=253)
    database: str = Field(min_length=1,max_length=63)
    user: str = Field(min_length=1,max_length=63)
    password: SecretStr
    schema_name: str = Field(default="public",max_length=63)
    tables: list[str] = Field(min_length=1,max_length=20)
    refresh_minutes: int = Field(default=60,ge=15,le=1440)

class TransformRequest(BaseModel):
    operation: Literal["trim","drop_missing","deduplicate"]
    name: str = Field(min_length=1,max_length=100)

@router.get("")
def sources(user: User):
    return list_sources(user["id"])

@router.post("/postgres",status_code=201)
def add_postgres(body: PostgresSource,user: User):
    config = {"host":body.host.strip().lower(),"database":body.database,
              "user":body.user,"schema":body.schema_name,"tables":list(dict.fromkeys(body.tables))}
    try:
        password = encrypt(body.password.get_secret_value())
        catalog = discover(config,password)
    except Exception:
        raise HTTPException(422,"Connection rejected. Check the approved host, TLS, schema, read-only role and encryption configuration.")
    return create_source(user["id"],body.name,"postgres",catalog,config,password,refresh_minutes=body.refresh_minutes)

@router.post("/file",status_code=201)
def add_file(user: User,file: Annotated[UploadFile,File()],name: Annotated[str,Form(min_length=1,max_length=100)]):
    try:
        catalog,rows = parse_file(file.filename or "",file.file.read(MAX_BYTES+1))
    except Exception:
        raise HTTPException(422,"Invalid or oversized CSV/XLSX. Check headers, encoding and size limits.")
    finally:
        file.file.close()
    return create_source(user["id"],name,"file",catalog,rows=rows)

@router.get("/sync/history")
def history(user: User):
    return sync_history(user["id"])

@router.get("/{source_id}")
def details(source_id: UUID,user: User):
    row = get_source(user["id"],source_id)
    return {k:row[k] for k in ("id","name","kind","catalog","refreshed_at","refresh_minutes")}

@router.get("/{source_id}/profile")
def file_profile(source_id: UUID,user: User):
    row = get_source(user["id"],source_id)
    if row["kind"] != "file":
        raise HTTPException(422,"Profiling is available for uploaded files.")
    return profile(row["catalog"],row["file_rows"])

@router.post("/{source_id}/transform",status_code=201)
def transform_file(source_id: UUID,body: TransformRequest,user: User):
    row = get_source(user["id"],source_id)
    if row["kind"] != "file":
        raise HTTPException(422,"Transformations create a new file dataset, not changes to a live database.")
    result = transform(row["catalog"],row["file_rows"],body.operation)
    return create_source(user["id"],body.name,"file",row["catalog"],rows=result)

def refresh_source(account_id,source_id):
    row = get_source(account_id,source_id)
    if row["kind"] != "postgres":
        raise HTTPException(422,"Uploaded files are snapshots.")
    try:
        catalog = discover(row["config"],row["encrypted_password"])
    except Exception:
        record_refresh(account_id,source_id)
        raise HTTPException(502,"Source refresh failed. Check source configuration.")
    record_refresh(account_id,source_id,catalog)
    return {"status":"success","catalog":catalog}

@router.post("/{source_id}/refresh")
def refresh(source_id: UUID,user: User):
    return refresh_source(user["id"],source_id)

def execute_source(row,statement):
    if row["kind"] == "file":
        return query_file(row["catalog"],row["file_rows"],statement)
    return query_postgres(row["config"],row["encrypted_password"],row["catalog"],statement)
