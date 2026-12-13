"""Registration, password login, revocable sessions and recovery."""
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated
from uuid import uuid4
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field, field_validator
from psycopg.errors import UniqueViolation
from config.settings import get_settings
from app.auth.database import workspace_connect
from app.auth.security import hash_password, verify_password, DUMMY_HASH, new_token, token_digest
from app.auth.mail import configured, send_reset

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
log = logging.getLogger(__name__)

class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

class Register(Credentials):
    name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=12, max_length=128)
    invite_code: str = Field(default="", max_length=256)

    @field_validator("name")
    @classmethod
    def nonempty(cls, value):
        if not value.strip():
            raise ValueError("Name is required.")
        return value.strip()

class Forgot(BaseModel):
    email: EmailStr

class Reset(BaseModel):
    email: EmailStr
    code: str = Field(min_length=20, max_length=128)
    password: str = Field(min_length=12, max_length=128)

def rate_limit(bucket: str, maximum: int):
    # Commit the attempt separately even when the subsequent request fails.
    with workspace_connect() as conn:
        row = conn.execute("""
            INSERT INTO workspace.rate_limits(bucket, attempts, expires_at)
            VALUES (%s,1,now()+interval '15 minutes')
            ON CONFLICT(bucket) DO UPDATE SET
                attempts=CASE WHEN workspace.rate_limits.expires_at<=now() THEN 1 ELSE workspace.rate_limits.attempts+1 END,
                expires_at=CASE WHEN workspace.rate_limits.expires_at<=now() THEN now()+interval '15 minutes' ELSE workspace.rate_limits.expires_at END
            RETURNING attempts
        """, (token_digest(bucket),)).fetchone()
    if row["attempts"] > maximum:
        raise HTTPException(429, "Too many attempts. Try again in 15 minutes.")

def bearer(authorization: Annotated[str | None, Header()] = None):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Sign in required.")
    token = authorization[7:]
    if not 20 <= len(token) <= 128:
        raise HTTPException(401, "Invalid session.")
    return token_digest(token)

def current_user(digest: Annotated[str, Depends(bearer)]):
    with workspace_connect() as conn:
        row = conn.execute("""
            SELECT a.id,a.name,a.email,s.expires_at FROM workspace.sessions s
            JOIN workspace.accounts a ON a.id=s.account_id
            WHERE s.token_hash=%s AND s.expires_at>now()
        """, (digest,)).fetchone()
    if not row:
        raise HTTPException(401, "Session expired. Sign in again.")
    return row

@router.post("/register", status_code=201)
def register(body: Register, request: Request):
    email = str(body.email).lower()
    rate_limit("register:ip:" + (request.client.host if request.client else "unknown"), 30)
    rate_limit("register:email:" + email, 4)
    settings = get_settings()
    required = settings.registration_code
    if required and not secrets.compare_digest(body.invite_code.encode(), required.get_secret_value().encode()):
        raise HTTPException(403, "Registration code is invalid.")
    try:
        with workspace_connect() as conn:
            conn.execute("INSERT INTO workspace.accounts(id,name,email,password_hash) VALUES (%s,%s,%s,%s)",
                         (uuid4(), body.name, email, hash_password(body.password)))
    except UniqueViolation:
        raise HTTPException(409, "Account already exists. Sign in or reset your password.")
    return {"message": "Account created. Sign in to continue."}

@router.post("/login")
def login(body: Credentials, request: Request):
    email = str(body.email).lower()
    rate_limit("login:ip:" + (request.client.host if request.client else "unknown"), 120)
    rate_limit("login:email:" + email, 10)
    token = new_token()
    expiry = datetime.now(timezone.utc) + timedelta(hours=get_settings().session_hours)
    with workspace_connect() as conn:
        row = conn.execute("SELECT id,name,email,password_hash FROM workspace.accounts WHERE email=%s FOR UPDATE", (email,)).fetchone()
        valid = verify_password(body.password, row["password_hash"] if row else DUMMY_HASH)
        if not row or not valid:
            raise HTTPException(401, "Invalid email or password.")
        conn.execute("DELETE FROM workspace.sessions WHERE account_id=%s AND expires_at<=now()", (row["id"],))
        conn.execute("INSERT INTO workspace.sessions(token_hash,account_id,expires_at) VALUES (%s,%s,%s)",
                     (token_digest(token), row["id"], expiry))
    return {"token": token, "expires_at": expiry, "user": {k: row[k] for k in ("id","name","email")}}

@router.get("/me")
def me(user: Annotated[dict, Depends(current_user)]):
    return user

@router.post("/logout")
def logout(digest: Annotated[str, Depends(bearer)]):
    with workspace_connect() as conn:
        conn.execute("DELETE FROM workspace.sessions WHERE token_hash=%s", (digest,))
    return {"message": "Signed out."}

@router.post("/forgot")
def forgot(body: Forgot, request: Request):
    email = str(body.email).lower()
    if not configured():
        raise HTTPException(503, "Password recovery email is not configured.")
    rate_limit("forgot:ip:" + (request.client.host if request.client else "unknown"), 30)
    rate_limit("forgot:email:" + email, 3)
    token = new_token()
    with workspace_connect() as conn:
        row = conn.execute("SELECT id FROM workspace.accounts WHERE email=%s FOR UPDATE", (email,)).fetchone()
        if row:
            conn.execute("DELETE FROM workspace.password_resets WHERE account_id=%s", (row["id"],))
            conn.execute("INSERT INTO workspace.password_resets VALUES (%s,%s,now()+interval '15 minutes')", (token_digest(token), row["id"]))
    if row:
        try:
            send_reset(email, token)
        except Exception:
            log.warning("Password recovery delivery failed")
            # Keep the response identical for existing and nonexistent accounts.
    return {"message": "If the account exists, a recovery code will be sent."}

@router.post("/reset")
def reset(body: Reset, request: Request):
    email = str(body.email).lower()
    rate_limit("reset:ip:" + (request.client.host if request.client else "unknown"), 60)
    rate_limit("reset:email:" + email, 8)
    with workspace_connect() as conn:
        account = conn.execute("SELECT id FROM workspace.accounts WHERE email=%s FOR UPDATE", (email,)).fetchone()
        if not account:
            raise HTTPException(400, "Invalid or expired recovery code.")
        result = conn.execute("DELETE FROM workspace.password_resets WHERE token_hash=%s AND account_id=%s AND expires_at>now() RETURNING account_id", (token_digest(body.code), account["id"])).fetchone()
        if not result:
            raise HTTPException(400, "Invalid or expired recovery code.")
        conn.execute("UPDATE workspace.accounts SET password_hash=%s WHERE id=%s", (hash_password(body.password), account["id"]))
        conn.execute("DELETE FROM workspace.sessions WHERE account_id=%s", (account["id"],))
        conn.execute("DELETE FROM workspace.password_resets WHERE account_id=%s", (account["id"],))
    return {"message": "Password reset. Sign in with your new password."}
