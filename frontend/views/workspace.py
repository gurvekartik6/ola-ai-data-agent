"""Chat-first workspace: dataset-aware conversations and structured evidence."""
import json
import re
import pandas as pd
import streamlit as st
from api_client import request,ApiError
from ui import navigate,status_call
from views.datasets import show_profile

def literal(value):
    return re.sub(r"([\\`*_{}\[\]()#+!|>~])",r"\\\1",str(value))

def dashboard(token):
    st.title("Workspace overview")
    st.caption("Monitor your datasets, record coverage and conversation activity.")
    _,refresh,upload=st.columns([4,1,1.3])
    with refresh:
        if st.button("Refresh",icon=":material/refresh:",width="stretch"):
            st.rerun()
    with upload:
        st.button("Upload CSV",icon=":material/upload_file:",type="primary",width="stretch",on_click=navigate,args=("datasets",))
    try:
        result=request("/api/dashboard",token=token,loading="Loading workspace metrics...")
    except ApiError as exc:
        st.error(str(exc))
        return
    for col,label,key in zip(st.columns(4),["Datasets","Records","Chunks","Conversations"],["datasets","rows","chunks","conversations"]):
        col.metric(label,f'{result[key]:,}')
    st.caption(f'Storage: {result["bytes"]/1_000_000:.2f} MB of 60 MB input allowance')
    st.progress(min(result["bytes"]/60_000_000,1.0))
    if not result["datasets"]:
        with st.container(border=True):
            st.subheader("Your workspace is ready")
            st.write("Upload your first CSV to unlock dataset insights and analytical conversations.")
            st.button("Add your first dataset",type="primary",on_click=navigate,args=("datasets",))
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
    answer=result.get("answer") or {}
    st.subheader(literal(answer.get("title","Dataset quality report" if result.get("route")=="profile" else "Analysis result")))
    if answer.get("summary"):
        st.markdown(literal(answer["summary"]))
    findings=answer.get("findings",[])[:8]
    for offset in range(0,len(findings),4):
        group=findings[offset:offset+4]
        for col,item in zip(st.columns(len(group)),group):
            col.metric(literal(item["label"]),literal(item["value"]))
    if result.get("route")=="profile":
        show_profile(result["profile"])
    else:
        if not answer:
            st.caption(f'Analyzed {result.get("analyzed_rows",0):,} records across all dataset chunks.')
        rows=result.get("rows",[])
        if result.get("truncated"):
            st.warning("Output is limited to 200 rows or 1 MB. The full accepted input was analyzed.")
        if rows:
            frame=pd.DataFrame(rows)
            spec=result.get("chart") or {}
            if spec.get("x") in frame.columns and spec.get("y") in frame.columns and spec.get("kind") in {"bar","line"}:
                try:
                    plot=frame[[spec["x"],spec["y"]]].copy()
                    plot[spec["y"]]=pd.to_numeric(plot[spec["y"]],errors="raise")
                    if spec["kind"]=="line":
                        st.line_chart(plot,x=spec["x"],y=spec["y"])
                    else:
                        st.bar_chart(plot,x=spec["x"],y=spec["y"])
                except (ValueError,TypeError):
                    st.caption("Chart unavailable; the result table is shown below.")
            st.dataframe(frame,width="stretch",hide_index=True)
        else:
            st.info("No matching records.")
    if answer.get("note"):
        st.caption(literal(answer["note"]))
    if result.get("sql"):
        with st.expander("Query and methodology",icon=":material/code:"):
            st.code(result["sql"],language="sql")
    report="\n".join([str(answer.get("title","Analysis result")),str(answer.get("summary",""))]+
        [f'{i["label"]}: {i["value"]}' for i in findings]+[str(answer.get("note",""))])
    a,b=st.columns(2)
    a.download_button("Download report",report,"analysis.txt","text/plain",key="txt_"+message_id,icon=":material/download:",width="stretch")
    b.download_button("Export data",json.dumps(result,ensure_ascii=False,default=str,indent=2),"analysis.json","application/json",key="json_"+message_id,icon=":material/data_object:",width="stretch")

def conversation_actions(token,thread):
    with st.popover("Manage chat",icon=":material/more_horiz:"):
        with st.form("rename_"+thread["id"]):
            name=st.text_input("Conversation name",value=thread["title"],max_chars=100)
            rename=st.form_submit_button("Rename",width="stretch")
        if rename:
            try:
                request("/api/conversations/"+thread["id"],method="PATCH",token=token,json={"title":name},loading="Renaming chat...")
                st.rerun()
            except ApiError as exc:
                st.error(str(exc))
        confirmed=st.checkbox("Permanently delete this conversation",key="confirm_chat_"+thread["id"])
        if st.button("Delete chat",disabled=not confirmed,key="delete_chat_"+thread["id"],width="stretch"):
            try:
                request("/api/conversations/"+thread["id"],method="DELETE",token=token,loading="Deleting chat...")
                st.session_state.pop("active_thread",None)
                st.session_state.pop("failed_question",None)
                st.session_state.pop("history_limit",None)
                st.rerun()
            except ApiError as exc:
                st.error(str(exc))

def analyst(token,history,datasets,config):
    if not datasets:
        st.title("What would you like to analyze?")
        st.caption("Start a conversation with your own data.")
        with st.container(border=True):
            st.subheader("Upload a CSV to get started")
            st.write("Ask about trends, totals, data quality and more after importing your dataset.")
            st.button("Upload CSV",type="primary",icon=":material/upload_file:",on_click=navigate,args=("datasets",))
        return
    by_id={row["id"]:row for row in datasets}
    thread=next((t for t in history if t["id"]==st.session_state.get("active_thread")),None)
    if thread and thread["dataset_id"] not in by_id:
        thread=None
    if thread:
        dataset_id=thread["dataset_id"]
        title,tools=st.columns([5,1.5])
        title.title(literal(thread["title"]))
        with tools:
            conversation_actions(token,thread)
    else:
        st.title("What would you like to analyze?")
        ids=list(by_id)
        preferred=st.session_state.get("active_dataset")
        if st.session_state.get("draft_dataset") not in ids:
            st.session_state["draft_dataset"]=preferred if preferred in ids else ids[0]
        dataset_id=st.selectbox("Select a dataset",ids,
            format_func=lambda key:f'{by_id[key]["name"]} · {by_id[key]["row_count"]:,} records',key="draft_dataset")
        st.session_state["active_dataset"]=dataset_id
    data=by_id[dataset_id]
    st.caption(literal(f'{data["name"]} · {data["row_count"]:,} records · {data["chunk_count"]} chunks · {config.get("model") or "Built-in analytics"}'))
    if config.get("provider")=="builtin":
        st.caption("Built-in mode: profiling, counts, previews, simple aggregates and read-only SQL. Local model mode supports broader natural-language questions.")
    else:
        st.caption("Only schema, questions and bounded previous question/SQL context are supplied to the configured model. Do not enter sensitive data in prompts.")
    messages=[]
    if thread:
        try:
            limit=st.session_state.get("history_limit",12)
            messages=request("/api/conversations/"+thread["id"]+"?limit="+str(limit),token=token,loading="Opening conversation...")
            if len(messages)==limit and limit<100:
                if st.button("Load older messages",key="older_messages"):
                    st.session_state["history_limit"]=min(limit+12,100)
                    st.rerun()
        except ApiError as exc:
            st.error(str(exc))
            return
    if not messages:
        st.write("Explore your dataset with a suggested question or type your own.")
        suggestions=["How many records are there?","Summarize data quality and missing values","Show the first 10 records","Describe the dataset columns"]
        for col,prompt in zip(st.columns(2),suggestions[:2]):
            col.button(prompt,key="starter_"+prompt,width="stretch",on_click=lambda p=prompt:st.session_state.update(pending_prompt=p))
        for col,prompt in zip(st.columns(2),suggestions[2:]):
            col.button(prompt,key="starter_"+prompt,width="stretch",on_click=lambda p=prompt:st.session_state.update(pending_prompt=p))
    for message in messages:
        with st.chat_message("user",avatar=":material/person:"):
            st.markdown(literal(message["question"]))
        with st.chat_message("assistant",avatar=":material/analytics:"):
            render_result(message["result"],message["id"])
    failed=st.session_state.get("failed_question")
    if failed and failed["dataset_id"]==dataset_id and failed.get("thread_id")== (thread["id"] if thread else None):
        st.warning("The last request failed. You can retry the question.")
        st.text(failed["question"])
        if st.button("Retry question",icon=":material/refresh:"):
            st.session_state["pending_prompt"]=failed["question"]
        if st.button("Dismiss",key="dismiss_failed"):
            st.session_state.pop("failed_question",None)
            st.rerun()
    typed=st.chat_input("Ask anything about your CSV",max_chars=2000)
    pending=st.session_state.pop("pending_prompt","")
    question=(typed or pending).strip()
    if not question:
        return
    with st.chat_message("user",avatar=":material/person:"):
        st.markdown(literal(question))
    with st.chat_message("assistant",avatar=":material/analytics:"):
        with st.status("Analyzing your dataset...",expanded=True) as status:
            try:
                if not thread:
                    st.write("Creating a private conversation")
                    thread=request("/api/conversations",method="POST",token=token,loading=False,
                        json={"title":question[:100],"dataset_id":dataset_id})
                    st.session_state["active_thread"]=thread["id"]
                st.write("Preparing the query and reusing the dataset when available")
                request("/api/analyze",method="POST",token=token,loading=False,json={"question":question,"conversation_id":thread["id"]})
                st.write("Analysis saved to your conversation")
                status.update(label="Analysis complete",state="complete",expanded=False)
            except ApiError as exc:
                st.session_state["failed_question"]={"question":question,"dataset_id":dataset_id,"thread_id":thread["id"] if thread else None}
                status.update(label="Analysis failed",state="error",expanded=True)
                st.error(str(exc))
                st.button("Retry question",key="after_failure",icon=":material/refresh:",
                          on_click=lambda:st.session_state.update(pending_prompt=question))
                return
    st.session_state.pop("failed_question",None)
    st.rerun()

def diagnostics(token):
    st.title("System status")
    for label,path in [("Backend","/api/live"),("Workspace storage","/api/ready"),("Analysis configuration","/api/ai/config")]:
        try:
            response=request(path,token=token,loading="Checking "+label.lower()+"...")
            st.success(label+": available")
            if path.endswith("config"):
                st.caption(literal(f'Provider: {response["provider"]} · {response.get("model") or "No external model"}'))
        except ApiError as exc:
            st.error(label+": "+str(exc))
    if st.button("Test analysis engine",type="primary",icon=":material/health_and_safety:"):
        try:
            status_call("Checking analysis engine...",lambda:request("/api/ai/check",method="POST",token=token,loading=False))
            st.success("Analysis engine passed the connectivity check.")
        except ApiError as exc:
            st.error(str(exc))
