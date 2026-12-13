"""Backend transport, consistent loading states and safe errors."""
import os
from contextlib import nullcontext
import httpx
import streamlit as st

class ApiError(Exception):
    def __init__(self,message,status=None):
        super().__init__(message)
        self.status=status

def request(path,*,method="GET",token=None,loading=None,**kwargs):
    base=os.getenv("DATAHELM_API_URL","http://127.0.0.1:8000").rstrip("/")
    headers={"Authorization":f"Bearer {token}"} if token else {}
    wait=st.spinner(loading or "Loading...",show_time=True) if loading is not False else nullcontext()
    try:
        with wait:
            with httpx.Client(timeout=httpx.Timeout(180,connect=8)) as client:
                response=client.request(method,base+path,headers=headers,**kwargs)
            if response.is_error:
                try:
                    detail=response.json().get("detail")
                except (ValueError,AttributeError):
                    detail=None
                raise ApiError(detail if isinstance(detail,str) else "Request failed. Check the supplied values.",response.status_code)
            return response.json()
    except (httpx.HTTPError,ValueError) as exc:
        raise ApiError("The backend is unavailable or the connection was interrupted. Please retry.") from exc
