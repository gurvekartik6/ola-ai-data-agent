"""Authenticated analytics, data quality and diagnostics views."""
import json
import pandas as pd
import streamlit as st
from api_client import request, ApiError

def dashboard(token):
    st.title("Operations overview")
    st.caption("Live indicators from the connected PostgreSQL database.")
    if st.button("Refresh metrics"):
        st.rerun()
    try:
        result = request("/api/dashboard", token=token)
    except ApiError as exc:
        st.error(str(exc))
        return
    metrics = st.columns(4)
    for col, label, key in zip(metrics, ["Rides", "Completed", "Paid revenue", "Average rating"], ["rides", "completed", "revenue", "rating"]):
        value = result.get(key)
        col.metric(label, "—" if value is None else value)
    if not result["rides"]:
        st.info("No rides have been ingested. Metrics reflect the empty database.")
    if result["by_status"]:
        st.subheader("Rides by status")
        st.bar_chart(pd.DataFrame(result["by_status"]).set_index("status"))

def analyst(token):
    st.title("AI data analyst")
    st.caption("Review the generated SQL and returned evidence. Queries are bounded and read-only.")
    with st.form("question"):
        question = st.text_area("Ask about the dataset", placeholder="What is the total paid revenue?", max_chars=2000)
        submitted = st.form_submit_button("Run analysis", type="primary")
    if submitted:
        st.session_state.pop("analysis", None)
        if not question.strip():
            st.warning("Enter a question.")
        else:
            try:
                with st.spinner("Analyzing your question..."):
                    st.session_state["analysis"] = request("/api/analyze", method="POST", token=token, json={"question": question})
            except ApiError as exc:
                st.error(str(exc))
    result = st.session_state.get("analysis")
    if result:
        if result.get("sql"):
            st.code(result["sql"], language="sql")
        if "rows" in result:
            frame = pd.DataFrame(result["rows"])
            st.dataframe(frame, use_container_width=True)
            # JSON avoids spreadsheet formula interpretation of arbitrary text.
            st.download_button("Export results (JSON)", json.dumps(result, default=str, indent=2), "analysis.json", "application/json")
        else:
            st.info(result.get("message", "No result."))

def quality(token):
    st.title("Data quality workspace")
    st.write("Upload a UTF-8 CSV to inspect its structure and missing values. Files are not written to the database.")
    file = st.file_uploader("Dataset", type=["csv"])
    if st.button("Profile dataset", disabled=file is None, type="primary"):
        st.session_state.pop("profile", None)
        try:
            with st.spinner("Inspecting the file..."):
                st.session_state["profile"] = request("/api/profile", method="POST", token=token, files={"file": (file.name, file.getvalue(), "text/csv")})
        except ApiError as exc:
            st.error(str(exc))
    result = st.session_state.get("profile")
    if result:
        st.metric("Rows", result["row_count"])
        st.dataframe(pd.DataFrame({"column": result["columns"], "missing": [result["missing_values"][c] for c in result["columns"]]}), use_container_width=True)
        st.download_button("Export profile", json.dumps(result, indent=2), "profile.json", "application/json")

def diagnostics(token):
    st.title("System status")
    for label, path in [("Backend", "/api/live"), ("PostgreSQL", "/api/ready")]:
        try:
            request(path)
            st.success(label + ": reachable")
        except ApiError as exc:
            st.error(label + ": " + str(exc))
    if st.button("Test Gemini connection"):
        try:
            with st.spinner("Checking model provider..."):
                request("/api/ai/check", method="POST", token=token)
            st.success("Gemini returned the expected response.")
        except ApiError as exc:
            st.error(str(exc))
