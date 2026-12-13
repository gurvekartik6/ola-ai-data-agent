"""Public landing and workspace sign-in views."""
import streamlit as st
from api_client import request, ApiError

def landing():
    st.title("DataHelm AI")
    st.subheader("Turn operational data into decisions.")
    st.write("Ask questions about ride operations, inspect data quality and explore measurable business indicators in one workspace.")
    a, b, c = st.columns(3)
    a.info("SQL intelligence\n\nNatural language analytics with read-only database access.")
    b.info("Data engineering\n\nInspect datasets and identify missing values.")
    c.info("Operations overview\n\nExplore ride, revenue and service indicators.")
    st.divider()
    st.subheader("How it works")
    st.write("Connect to the workspace, choose an analysis task, review the evidence and export your results.")
    st.caption("DataHelm AI · Independent data analytics project")

def login():
    st.title("Sign in to your workspace")
    st.write("Use the workspace access token issued by your administrator.")
    with st.form("login", clear_on_submit=True):
        token = st.text_input("Workspace access token", type="password")
        submit = st.form_submit_button("Sign in", type="primary")
    if submit:
        try:
            request("/api/session", token=token)
        except ApiError as exc:
            st.error(str(exc))
            return
        st.session_state["token"] = token
        st.rerun()
