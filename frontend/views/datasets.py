"""Upload, inspect and manage account-owned CSV datasets."""
import json
import pandas as pd
import streamlit as st
from api_client import request,ApiError
from ui import navigate

def choose_dataset(token,key):
    sources=request("/api/datasets",token=token)
    if not sources:
        st.info("Upload a CSV on the Datasets page to begin.")
        return None
    labels={row["id"]:f'{row["name"]} · {row["row_count"]:,} rows' for row in sources}
    ids=list(labels)
    if st.session_state.get(key) not in ids:
        preferred=st.session_state.get("active_dataset")
        st.session_state[key]=preferred if preferred in ids else ids[0]
    selected=st.selectbox("Dataset",ids,format_func=labels.get,key=key)
    st.session_state["active_dataset"]=selected
    return selected

def show_profile(metadata):
    columns=metadata["columns"]
    a,b,c=st.columns(3)
    a.metric("Records",f'{metadata["row_count"]:,}')
    b.metric("Columns",len(columns))
    c.metric("Chunks",metadata["chunk_count"])
    frame=pd.DataFrame([{"Original heading":c["original"],"SQL column":c["name"],
                         "Detected type":c["type"],"Missing":c["missing"]} for c in columns])
    st.dataframe(frame,width="stretch",hide_index=True)
    if any(c["missing"] for c in columns):
        st.subheader("Missing values by column")
        st.bar_chart(frame.set_index("SQL column")["Missing"])
    else:
        st.success("No missing cells detected.")
    st.caption("Blank or whitespace-only cells count as missing. Types are inferred across all chunks; dates and mixed values remain text.")

def datasets(token):
    st.title("Datasets")
    st.write("Upload any UTF-8 CSV with a header row. Your files are private to your account.")
    st.caption("Limits: 20 MB, 100,000 data records, 100 columns, 2 million cells per file; 10 datasets and 60 MB per account. Larger accepted files are processed in chunks.")
    with st.form("dataset_upload",clear_on_submit=True,border=True):
        file=st.file_uploader("Select CSV",type=["csv"])
        name=st.text_input("Dataset name (optional)",max_chars=150)
        delimiter=st.selectbox("Delimiter",["Comma","Semicolon","Tab","Pipe"])
        submit=st.form_submit_button("Upload and inspect",type="primary",width="stretch",icon=":material/upload_file:")
    if submit:
        if file is None:
            st.warning("Select a CSV file first.")
        else:
            try:
                with st.status("Processing CSV...",expanded=True) as status:
                    st.write("Validating records, detecting types and saving chunks")
                    result=request("/api/datasets",method="POST",token=token,loading=False,
                        data={"name":name.strip() or file.name[:150],"delimiter":{"Comma":",","Semicolon":";","Tab":"\t","Pipe":"|"}[delimiter]},
                        files={"file":(file.name,file.getvalue(),"text/csv")})
                    status.update(label="CSV imported",state="complete",expanded=False)
                st.session_state["active_dataset"]=result["id"]
                st.session_state.pop("dataset_explorer",None)
                st.session_state.pop("draft_dataset",None)
                st.session_state["uploaded_notice"]="Dataset imported successfully."
                st.rerun()
            except ApiError as exc:
                st.error(str(exc))
    if notice:=st.session_state.pop("uploaded_notice",None):
        st.success(notice)
    try:
        selected=choose_dataset(token,"dataset_explorer")
        if not selected:
            return
        result=request("/api/datasets/"+selected,token=token)
    except ApiError as exc:
        st.error(str(exc))
        return
    st.divider()
    st.subheader("Dataset profile")
    def start_analysis():
        st.session_state["active_dataset"]=selected
        st.session_state.pop("active_thread",None)
        st.session_state.pop("draft_dataset",None)
        st.session_state.pop("failed_question",None)
        st.session_state.pop("pending_prompt",None)
        st.session_state.pop("history_limit",None)
        navigate("chat")
    st.button("Analyze in new chat",type="primary",icon=":material/chat:",on_click=start_analysis)
    metadata=result["dataset"]["metadata"]
    show_profile(metadata)
    st.subheader("Preview (first 10 records)")
    if result["sample"]:
        st.dataframe(pd.DataFrame(result["sample"]),width="stretch",hide_index=True)
    else:
        st.info("This CSV contains headers but no data records.")
    st.download_button("Download schema and profile",json.dumps(metadata,ensure_ascii=False,indent=2),
                       "dataset-profile.json","application/json")
    with st.expander("Delete this dataset"):
        st.warning("Deletion permanently removes the dataset, its stored chunks and its associated conversations.")
        confirm=st.checkbox("I understand and want to delete this dataset.",key="confirm_"+selected)
        if st.button("Delete dataset",disabled=not confirm,key="delete_"+selected):
            try:
                request("/api/datasets/"+selected,method="DELETE",token=token)
                st.session_state.pop("active_dataset",None)
                st.session_state.pop("active_thread",None)
                st.session_state.pop("draft_dataset",None)
                st.rerun()
            except ApiError as exc:
                st.error(str(exc))

def quality(token):
    st.title("Data quality")
    st.caption("Deterministic quality metrics calculated from every uploaded record.")
    try:
        selected=choose_dataset(token,"quality_dataset")
        if selected:
            result=request("/api/datasets/"+selected,token=token)
            show_profile(result["dataset"]["metadata"])
    except ApiError as exc:
        st.error(str(exc))
