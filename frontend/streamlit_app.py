"""Native Streamlit navigation and account-scoped conversation sidebar."""
import streamlit as st
from api_client import request,ApiError
from ui import theme,nav_button,navigate
from views.public import landing,login,register,forgot,reset
from views.workspace import dashboard,analyst,diagnostics
from views.datasets import datasets,quality
from views.account import account

st.set_page_config(page_title="DataHelm AI",page_icon=":material/analytics:",layout="wide",initial_sidebar_state="auto")
theme()

def new_chat():
    st.session_state.pop("active_thread",None)
    st.session_state.pop("draft_dataset",None)
    st.session_state.pop("pending_prompt",None)
    st.session_state.pop("failed_question",None)
    navigate("chat")

def open_thread(thread):
    st.session_state["active_thread"]=thread["id"]
    st.session_state["active_dataset"]=thread["dataset_id"]
    st.session_state.pop("draft_dataset",None)
    st.session_state.pop("pending_prompt",None)
    st.session_state.pop("failed_question",None)
    navigate("chat")

token=st.session_state.get("token")
if not token:
    public={"home":landing,"login":login,"register":register,"forgot":forgot,"reset":reset}
    if st.session_state.get("page") not in public:
        navigate("home")
    brand,home,sign,join=st.columns([5,1,1,1.5])
    brand.markdown("**DataHelm AI**")
    with home:
        nav_button("Home","home")
    with sign:
        nav_button("Sign in","login")
    with join:
        nav_button("Get started","register")
    st.divider()
    if notice:=st.session_state.pop("notice",None):
        st.info(notice)
    public[st.session_state["page"]]()
    st.stop()

try:
    user=request("/api/auth/me",token=token,loading="Checking session...")
except ApiError as exc:
    if exc.status==401:
        st.session_state.clear()
        st.session_state["notice"]="Your session expired. Sign in again."
        navigate("login")
        st.rerun()
    st.error(str(exc))
    if st.button("Retry connection"):
        st.rerun()
    st.stop()

pages={"chat":analyst,"overview":dashboard,"datasets":datasets,"quality":quality,"account":account,"status":diagnostics}
if st.session_state.get("page") not in pages:
    navigate("chat")
with st.sidebar:
    st.markdown("### DataHelm AI")
    st.caption("Your data workspace")
    st.button("New chat",icon=":material/add:",type="primary",width="stretch",on_click=new_chat)
    nav_button("Overview","overview",":material/dashboard:")
    nav_button("Datasets","datasets",":material/folder_open:")
    nav_button("Data quality","quality",":material/fact_check:")
    st.divider()
    st.caption("CONVERSATIONS")
    search=st.text_input("Search conversations",placeholder="Search chats",label_visibility="collapsed",key="chat_search")
    try:
        history=request("/api/conversations",token=token,loading="Loading conversations...")
        for thread in history:
            if search.casefold() not in thread["title"].casefold():
                continue
            st.button(thread["title"],key="history_"+thread["id"],width="stretch",
                type="secondary" if thread["id"]==st.session_state.get("active_thread") else "tertiary",
                icon=":material/chat_bubble_outline:",on_click=open_thread,args=(thread,))
        if not history:
            st.caption("Your conversations will appear here.")
    except ApiError as exc:
        history=[]
        st.caption(str(exc))
    st.divider()
    nav_button("Account","account",":material/person:")
    nav_button("System status","status",":material/monitor_heart:")
    st.caption(user["name"])
    if st.button("Sign out",icon=":material/logout:",width="stretch"):
        try:
            request("/api/auth/logout",method="POST",token=token,loading="Signing out...")
        except ApiError:
            st.session_state["notice"]="Local session cleared; server revocation was not confirmed."
            notice=st.session_state["notice"]
            st.session_state.clear()
            st.session_state["notice"]=notice
        else:
            st.session_state.clear()
        navigate("login")
        st.rerun()
if st.session_state["page"]=="chat":
    analyst(token,history)
else:
    pages[st.session_state["page"]](token)
