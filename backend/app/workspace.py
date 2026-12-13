"""Account-scoped conversation persistence and retrieval."""
from typing import Annotated
from uuid import UUID, uuid4
from fastapi import APIRouter, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field
from app.auth.router import current_user
from app.auth.database import workspace_connect

router = APIRouter(prefix="/api/conversations", tags=["Workspace"])
User = Annotated[dict, Depends(current_user)]

class ConversationCreate(BaseModel):
    title: str = Field(default="New analysis", min_length=1, max_length=100)

@router.get("")
def list_conversations(user: User):
    with workspace_connect() as conn:
        return conn.execute("SELECT id,title,created_at FROM workspace.conversations WHERE account_id=%s ORDER BY created_at DESC LIMIT 100", (user["id"],)).fetchall()

@router.post("", status_code=201)
def create_conversation(body: ConversationCreate, user: User):
    with workspace_connect() as conn:
        return conn.execute("INSERT INTO workspace.conversations(id,account_id,title) VALUES (%s,%s,%s) RETURNING id,title,created_at", (uuid4(), user["id"], body.title)).fetchone()

def require_conversation(conn, conversation_id, account_id):
    row = conn.execute("SELECT id FROM workspace.conversations WHERE id=%s AND account_id=%s", (conversation_id, account_id)).fetchone()
    if not row:
        raise HTTPException(404, "Conversation not found.")

@router.get("/{conversation_id}")
def messages(conversation_id: UUID, user: User):
    with workspace_connect() as conn:
        require_conversation(conn, conversation_id, user["id"])
        return conn.execute("SELECT id,question,result,created_at FROM (SELECT id,question,result,created_at FROM workspace.messages WHERE conversation_id=%s ORDER BY created_at DESC,id DESC LIMIT 100) recent ORDER BY created_at,id", (conversation_id,)).fetchall()

def save_result(conversation_id, account_id, question, result):
    with workspace_connect() as conn:
        require_conversation(conn, conversation_id, account_id)
        conn.execute("INSERT INTO workspace.messages(id,conversation_id,question,result) VALUES (%s,%s,%s,%s)", (uuid4(), conversation_id, question, Jsonb(jsonable_encoder(result))))
