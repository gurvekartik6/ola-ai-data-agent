"""Streamlit entry point with explicit public and protected routes."""
import streamlit as st
from views.public import landing, login
from views.workspace import dashboard, analyst, quality, diagnostics

st.set_page_config(page_title="DataHelm AI", page_icon="📊", layout="wide")
st.sidebar.title("DataHelm AI")
token = st.session_state.get("token")
if not token:
    page = st.sidebar.radio("Navigation", ["Home", "Sign in"])
    if page == "Home":
        landing()
    else:
        login()
else:
    pages = {"Overview": dashboard, "AI analyst": analyst, "Data quality": quality, "System status": diagnostics}
    selected = st.sidebar.radio("Workspace", list(pages))
    if st.sidebar.button("Sign out"):
        st.session_state.clear()
        st.rerun()
    pages[selected](token)
st.sidebar.caption("DataHelm AI · Analytics workspace")
