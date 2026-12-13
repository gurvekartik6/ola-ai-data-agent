"""Authenticated, account-scoped CSV upload and inspection routes."""
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter,Depends,HTTPException,UploadFile,File,Form
from app.auth.router import current_user
from app.csv_store import list_datasets,save_dataset,preview,delete_dataset

router=APIRouter(prefix="/api/datasets",tags=["CSV datasets"])
User=Annotated[dict,Depends(current_user)]

@router.get("")
def datasets(user:User):
    return list_datasets(user["id"])

@router.post("",status_code=201)
def upload(user:User,file:Annotated[UploadFile,File()],name:Annotated[str,Form(min_length=1,max_length=150)],
           delimiter:Annotated[str,Form()]=","):
    try:
        if not (file.filename or "").lower().endswith(".csv"):
            raise ValueError("Only CSV files are accepted.")
        if not name.strip():
            raise ValueError("Dataset name is required.")
        return save_dataset(user["id"],name.strip(),file.file,delimiter)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    finally:
        file.file.close()

@router.get("/{dataset_id}")
def inspect(dataset_id:UUID,user:User):
    return preview(user["id"],dataset_id)

@router.delete("/{dataset_id}")
def remove(dataset_id:UUID,user:User):
    delete_dataset(user["id"],dataset_id)
    return {"status":"deleted"}
