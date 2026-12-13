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
    st.caption("Your conversation history is saved to your account. Each question is analyzed independently.")
    try:
        conversations = request("/api/conversations", token=token)
    except ApiError as exc:
        st.error(str(exc))
        return
    with st.expander("Create a conversation", expanded=not conversations):
        with st.form("new_thread", clear_on_submit=True):
            title = st.text_input("Conversation title", value="New analysis", max_chars=100)
            create = st.form_submit_button("Create conversation")
        if create:
            try:
                thread = request("/api/conversations", method="POST", token=token, json={"title": title.strip() or "New analysis"})
                st.session_state["thread"] = thread["id"]
                st.rerun()
            except ApiError as exc:
                st.error(str(exc))
    if not conversations:
        st.info("Create a conversation to begin.")
        return
    by_id = {thread["id"]: thread for thread in conversations}
    ids = list(by_id)
    if st.session_state.get("thread") not in ids:
        st.session_state["thread"] = ids[0]
    thread_id = st.selectbox("Your conversations", ids, format_func=lambda key: by_id[key]["title"] + " · " + by_id[key]["created_at"][:10], key="thread")
    try:
        messages = request("/api/conversations/" + thread_id, token=token)
    except ApiError as exc:
        st.error(str(exc))
        return
    if not messages:
        st.info("Start by asking a question about your dataset.")
    for message in messages:
        with st.chat_message("user"):
            st.text(message["question"])
        with st.chat_message("assistant"):
            result = message["result"]
            if result.get("sql"):
                with st.expander("Generated SQL"):
                    st.code(result["sql"], language="sql")
            if "rows" in result:
                st.dataframe(pd.DataFrame(result["rows"]), width="stretch", hide_index=True)
                st.download_button("Export result (JSON)", json.dumps(result, default=str, indent=2), "analysis.json", "application/json", key="export_" + message["id"])
            else:
                st.text(result.get("message", "No result."))
    if question := st.chat_input("Ask about the dataset", max_chars=2000):
        if question.strip():
            try:
                with st.spinner("Analyzing your question..."):
                    request("/api/analyze", method="POST", token=token, json={"question": question, "conversation_id": thread_id})
                st.rerun()
            except ApiError as exc:
                st.error(str(exc))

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
        st.dataframe(pd.DataFrame({"column": result["columns"], "missing": [result["missing_values"][c] for c in result["columns"]]}), width="stretch")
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
