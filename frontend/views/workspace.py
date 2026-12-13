"""Account-specific overview and contextual CSV analysis chat."""
import json
import pandas as pd
import streamlit as st
from api_client import request,ApiError
from views.datasets import choose_dataset,show_profile

def dashboard(token):
    st.title("Workspace overview")
    st.caption("Your uploaded datasets and saved analyses, fetched from PostgreSQL.")
    if st.button("Refresh overview"):
        st.rerun()
    try:
        result=request("/api/dashboard",token=token)
    except ApiError as exc:
        st.error(str(exc))
        return
    for col,label,key in zip(st.columns(4),["Datasets","Records","Chunks","Conversations"],["datasets","rows","chunks","conversations"]):
        col.metric(label,f'{result[key]:,}')
    st.caption(f'Storage: {result["bytes"]/1_000_000:.2f} MB of original CSV input (60 MB workspace limit).')
    if not result["datasets"]:
        st.info("Your workspace is ready. Open Datasets in the sidebar and upload your first CSV.")
        st.write("The overview will show actual uploaded data; no sample business figures are hardcoded.")
        return
    frame=pd.DataFrame(result["recent"])
    frame["Dataset"]=frame.apply(lambda row:row["name"]+" · "+str(row["id"])[:6],axis=1)
    st.subheader("Records by dataset")
    st.bar_chart(frame.set_index("Dataset")["row_count"])
    st.subheader("Recent datasets")
    st.dataframe(frame[["name","row_count","chunk_count","byte_count","created_at"]].rename(columns={
        "name":"Dataset","row_count":"Records","chunk_count":"Chunks","byte_count":"Bytes","created_at":"Uploaded"}),
        width="stretch",hide_index=True)

def render_result(result,message_id):
    if result.get("route")=="profile":
        show_profile(result["profile"])
        return
    if result.get("sql"):
        with st.expander("Generated SQL"):
            st.code(result["sql"],language="sql")
    st.caption(f'Analyzed {result.get("analyzed_rows",0):,} records across all dataset chunks.')
    if result.get("truncated"):
        st.warning("Output is limited to 200 rows or 1 MB. Use a more specific aggregate query for a smaller result.")
    rows=result.get("rows",[])
    if not rows:
        st.info("The query returned no matching records.")
        return
    frame=pd.DataFrame(rows)
    st.dataframe(frame,width="stretch",hide_index=True)
    spec=result.get("chart") or {}
    if spec.get("x") in frame.columns and spec.get("y") in frame.columns and spec.get("kind") in {"bar","line"}:
        try:
            numeric=pd.to_numeric(frame[spec["y"]],errors="raise")
            plot=frame[[spec["x"]]].copy()
            plot[spec["y"]]=numeric
            if spec["kind"]=="line":
                st.line_chart(plot,x=spec["x"],y=spec["y"])
            else:
                st.bar_chart(plot,x=spec["x"],y=spec["y"])
        except (ValueError,TypeError):
            st.caption("The result table is available; no compatible chart was produced.")
    st.download_button("Export analysis (JSON)",json.dumps(result,ensure_ascii=False,default=str,indent=2),
                       "analysis.json","application/json",key="export_"+message_id)

def analyst(token):
    st.title("AI data analyst")
    st.caption("Analyze your chosen CSV with natural language. Each conversation is pinned to one dataset.")
    try:
        dataset_id=choose_dataset(token,"analyst_dataset")
        if not dataset_id:
            return
        conversations=request("/api/conversations?dataset_id="+dataset_id,token=token)
    except ApiError as exc:
        st.error(str(exc))
        return
    thread_key="thread_"+dataset_id
    with st.expander("Create a conversation",expanded=not conversations):
        with st.form("create_thread_"+dataset_id,clear_on_submit=True):
            title=st.text_input("Conversation title",value="New analysis",max_chars=100)
            create=st.form_submit_button("Create conversation")
        if create:
            try:
                thread=request("/api/conversations",method="POST",token=token,json={
                    "title":title.strip() or "New analysis","dataset_id":dataset_id})
                st.session_state[thread_key]=thread["id"]
                st.rerun()
            except ApiError as exc:
                st.error(str(exc))
    if not conversations:
        st.info("Create a conversation to ask questions about your CSV.")
        return
    by_id={thread["id"]:thread for thread in conversations}
    ids=list(by_id)
    if st.session_state.get(thread_key) not in ids:
        st.session_state[thread_key]=ids[0]
    thread_id=st.selectbox("Your conversations",ids,format_func=lambda key:by_id[key]["title"]+" · "+by_id[key]["created_at"][:10],key=thread_key)
    try:
        messages=request("/api/conversations/"+thread_id,token=token)
    except ApiError as exc:
        st.error(str(exc))
        return
    st.caption("Gemini receives your question, column metadata and up to four prior question/SQL turns. Raw CSV rows and query result rows are not sent to the model. Avoid confidential details in prompts or column headings.")
    if not messages:
        st.info("Try: Count the records; summarize missing values; compare totals by category; show a monthly trend.")
    for message in messages:
        with st.chat_message("user"):
            st.text(message["question"])
        with st.chat_message("assistant"):
            render_result(message["result"],message["id"])
    if question:=st.chat_input("Ask about this dataset",max_chars=2000):
        if question.strip():
            try:
                with st.spinner("Generating and executing a read-only analysis..."):
                    request("/api/analyze",method="POST",token=token,json={"question":question,"conversation_id":thread_id})
                st.rerun()
            except ApiError as exc:
                st.error(str(exc))

def diagnostics(token):
    st.title("System status")
    for label,path in [("Backend","/api/live"),("Workspace storage","/api/ready")]:
        try:
            request(path)
            st.success(label+": reachable")
        except ApiError as exc:
            st.error(label+": "+str(exc))
    if st.button("Test Gemini connection"):
        try:
            with st.spinner("Checking model provider..."):
                request("/api/ai/check",method="POST",token=token)
            st.success("Gemini returned the expected response.")
        except ApiError as exc:
            st.error(str(exc))
