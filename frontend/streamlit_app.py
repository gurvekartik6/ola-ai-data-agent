"""Streamlit public pages and protected universal CSV workspace."""
import streamlit as st
from api_client import request,ApiError
from views.public import landing,login,register,forgot,reset
from views.workspace import dashboard,analyst,diagnostics
from views.datasets import datasets,quality
from views.account import account

st.set_page_config(page_title="DataHelm AI",layout="wide")
st.sidebar.title("DataHelm AI")
st.sidebar.caption("Universal CSV intelligence")
token=st.session_state.get("token")
if token:
    try:
        user=request("/api/auth/me",token=token)
    except ApiError as exc:
        if exc.status==401:
            st.session_state.clear()
            st.session_state["notice"]="Your session expired. Sign in again."
            st.rerun()
        st.error(str(exc))
        if st.button("Retry connection"):
            st.rerun()
        st.stop()
    st.sidebar.caption(user["name"])
    pages={"Overview":dashboard,"Datasets":datasets,"AI analyst":analyst,"Data quality":quality,"Account":account,"System status":diagnostics}
    selected=st.sidebar.radio("Workspace",list(pages))
    if st.sidebar.button("Sign out"):
        try:
            request("/api/auth/logout",method="POST",token=token)
        except ApiError:
            st.sidebar.warning("Server session revocation could not be confirmed.")
        finally:
            st.session_state.clear()
            st.rerun()
    pages[selected](token)
else:
    pages={"Home":landing,"Sign in":login,"Register":register,"Forgot password":forgot,"Reset password":reset}
    selected=st.sidebar.radio("Navigation",list(pages))
    if notice:=st.session_state.pop("notice",None):
        st.info(notice)
    pages[selected]()
