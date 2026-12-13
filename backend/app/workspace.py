"""Conversations are owned by one account and pinned to one immutable CSV dataset."""
from typing import Annotated
from uuid import UUID,uuid4
from fastapi import APIRouter,Depends,HTTPException,Query
from fastapi.encoders import jsonable_encoder
from psycopg.types.json import Jsonb
from pydantic import BaseModel,Field
from app.auth.router import current_user
from app.csv_store import scoped,require_dataset

router=APIRouter(prefix="/api/conversations",tags=["Workspace"])
User=Annotated[dict,Depends(current_user)]

class ConversationCreate(BaseModel):
    dataset_id: UUID
    title: str=Field(default="New analysis",min_length=1,max_length=100)

@router.get("")
def list_conversations(user:User,dataset_id:UUID|None=None):
    with scoped(user["id"]) as conn:
        if dataset_id:
            require_dataset(conn,user["id"],dataset_id)
            return conn.execute("""SELECT id,title,dataset_id,created_at FROM workspace.conversations
                WHERE account_id=%s AND dataset_id=%s ORDER BY created_at DESC LIMIT 100""",(user["id"],dataset_id)).fetchall()
        return conn.execute("""SELECT id,title,dataset_id,created_at FROM workspace.conversations
            WHERE account_id=%s AND dataset_id IS NOT NULL ORDER BY created_at DESC LIMIT 100""",(user["id"],)).fetchall()

@router.post("",status_code=201)
def create_conversation(body:ConversationCreate,user:User):
    with scoped(user["id"]) as conn:
        require_dataset(conn,user["id"],body.dataset_id)
        return conn.execute("""INSERT INTO workspace.conversations(id,account_id,title,dataset_id)
            VALUES (%s,%s,%s,%s) RETURNING id,title,dataset_id,created_at""",
            (uuid4(),user["id"],body.title.strip() or "New analysis",body.dataset_id)).fetchone()

def require_conversation(conn,conversation_id,account_id):
    row=conn.execute("SELECT id,dataset_id FROM workspace.conversations WHERE id=%s AND account_id=%s AND dataset_id IS NOT NULL",
                     (conversation_id,account_id)).fetchone()
    if not row:
        raise HTTPException(404,"Conversation not found.")
    return row

@router.get("/{conversation_id}")
def messages(conversation_id:UUID,user:User,limit:Annotated[int,Query(ge=1,le=100)]=12):
    with scoped(user["id"]) as conn:
        require_conversation(conn,conversation_id,user["id"])
        return conn.execute("""SELECT id,question,result,created_at FROM
            (SELECT id,question,result,created_at FROM workspace.messages WHERE conversation_id=%s
             ORDER BY created_at DESC,id DESC LIMIT %s) recent ORDER BY created_at,id""",(conversation_id,limit)).fetchall()

def context_for(account_id,conversation_id,include_history=True):
    with scoped(account_id) as conn:
        thread=require_conversation(conn,conversation_id,account_id)
        dataset=require_dataset(conn,account_id,thread["dataset_id"])
        if not include_history:
            return dataset,[]
        turns=conn.execute("""SELECT question,result->>'sql' AS sql FROM workspace.messages
            WHERE conversation_id=%s ORDER BY created_at DESC,id DESC LIMIT 4""",(conversation_id,)).fetchall()
        # Only prior questions and bounded SQL are sent to the model, never result rows.
        history=[{"question":t["question"][:1000],"sql":(t["sql"] or "")[:2000]} for t in reversed(turns)]
        return dataset,history

def save_result(conversation_id,account_id,question,result):
    with scoped(account_id) as conn:
        require_conversation(conn,conversation_id,account_id)
        conn.execute("INSERT INTO workspace.messages(id,conversation_id,question,result) VALUES (%s,%s,%s,%s)",
                     (uuid4(),conversation_id,question,Jsonb(jsonable_encoder(result))))

class RenameConversation(BaseModel):
    title:str=Field(min_length=1,max_length=100)

@router.patch("/{conversation_id}")
def rename(conversation_id:UUID,body:RenameConversation,user:User):
    title=body.title.strip()
    if not title:
        raise HTTPException(422,"Conversation title is required.")
    with scoped(user["id"]) as conn:
        require_conversation(conn,conversation_id,user["id"])
        return conn.execute("UPDATE workspace.conversations SET title=%s WHERE id=%s AND account_id=%s RETURNING id,title",(title,conversation_id,user["id"])).fetchone()

@router.delete("/{conversation_id}")
def delete(conversation_id:UUID,user:User):
    with scoped(user["id"]) as conn:
        require_conversation(conn,conversation_id,user["id"])
        conn.execute("DELETE FROM workspace.conversations WHERE id=%s AND account_id=%s",(conversation_id,user["id"]))
    return {"status":"deleted"}
