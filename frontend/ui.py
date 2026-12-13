"""Shared native Streamlit components: navigation, progress and theme."""
from contextlib import contextmanager
import streamlit as st

def theme():
    st.markdown("""<style>
    .block-container {max-width: 1120px; padding-top: 2rem; padding-bottom: 3rem;}
    [data-testid="stSidebar"] .block-container {padding-top: 1rem;}
    [data-testid="stChatMessage"] {border-radius: 16px; padding: 1rem;}
    [data-testid="stMetric"] {border: 1px solid rgba(120,140,160,.25); border-radius: 12px; padding: 12px;}
    [data-testid="stForm"] {border-radius: 16px;}
    div[data-testid="stButton"] button {border-radius: 9px; min-height: 2.5rem;}
    div[data-testid="stChatInput"] {border-radius: 16px;}
    </style>""",unsafe_allow_html=True)

def navigate(page):
    st.session_state["page"]=page

def nav_button(label,page,icon=None):
    st.button(label,key="nav_"+page,icon=icon,width="stretch",
              type="primary" if st.session_state.get("page")==page else "tertiary",
              on_click=navigate,args=(page,))

@contextmanager
def busy(label):
    with st.spinner(label,show_time=True):
        yield

def status_call(label,action):
    with st.status(label,expanded=True) as status:
        try:
            result=action()
        except Exception:
            status.update(label="Operation could not be completed",state="error",expanded=False)
            raise
        status.update(label="Completed",state="complete",expanded=False)
        return result

def page_header(title,description):
    st.title(title)
    st.caption(description)
