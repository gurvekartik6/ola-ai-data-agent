"""Shared styling, navigation and request status components."""
from contextlib import contextmanager
import streamlit as st

def theme():
    # Reserve space for Streamlit's fixed header instead of covering the navigation.
    st.markdown("""<style>
    :root {
        --dh-ink: #172b42;
        --dh-muted: #526579;
        --dh-accent: #126879;
        --dh-border: #dce5eb;
        --dh-surface: #ffffff;
    }
    [data-testid="stHeader"] {background: rgba(255,255,255,.96);}
    [data-testid="stMainBlockContainer"] {
        max-width: 1220px;
        padding-top: 4.5rem;
        padding-bottom: 3rem;
    }
    [data-testid="stSidebar"] {border-right: 1px solid var(--dh-border);}
    [data-testid="stSidebar"] [data-testid="stSidebarContent"] {padding-top: .5rem;}
    .dh-brand {display:flex;align-items:center;gap:12px;min-height:44px;}
    .dh-mark {display:grid;place-items:center;background:#126879;color:white;
        width:40px;height:40px;border-radius:11px;font-size:19px;font-weight:800;flex:none;}
    .dh-brand-name {font-size:1.16rem;font-weight:800;letter-spacing:-.035em;color:var(--dh-ink);line-height:1.25;}
    .dh-brand-note {font-size:.76rem;color:var(--dh-muted);line-height:1.5;}
    .st-key-public_nav {border-bottom:1px solid var(--dh-border);padding-bottom:1rem;margin-bottom:.75rem;}
    .st-key-public_hero {padding:1.25rem 0 .75rem;}
    .st-key-public_hero h1 {font-size:clamp(2.2rem,4.2vw,3.5rem);line-height:1.08;
        letter-spacing:-.045em;margin-bottom:.3rem;}
    .st-key-public_hero p {line-height:1.65;}
    .dh-eyebrow {color:var(--dh-accent);font-size:.76rem;font-weight:750;letter-spacing:.085em;margin-bottom:.6rem;}
    .dh-preview {background:#fff;border:1px solid var(--dh-border);border-radius:18px;
        padding:22px;box-shadow:0 12px 35px rgba(23,43,66,.07);}
    .dh-preview-head {display:flex;justify-content:space-between;align-items:center;gap:8px;
        border-bottom:1px solid var(--dh-border);padding-bottom:14px;margin-bottom:16px;}
    .dh-preview-head strong {font-size:.95rem;color:var(--dh-ink);}
    .dh-demo {font-size:.7rem;color:var(--dh-muted);}
    .dh-question {margin:0 0 16px auto;width:fit-content;max-width:100%;background:#eaf4f5;
        border-radius:12px 12px 3px 12px;padding:12px;color:var(--dh-ink);font-size:.9rem;}
    .dh-answer {font-size:.88rem;color:var(--dh-muted);line-height:1.5;}
    .dh-total {font-size:1.7rem;font-weight:750;color:var(--dh-ink);letter-spacing:-.035em;margin:.2rem 0 .9rem;}
    .dh-bar-row {display:grid;grid-template-columns:82px 1fr 44px;gap:9px;align-items:center;
        margin:9px 0;font-size:.76rem;color:var(--dh-muted);}
    .dh-track {background:#edf2f5;border-radius:4px;height:9px;}
    .dh-fill {height:9px;border-radius:4px;background:#126879;}
    .dh-preview-footer {border-top:1px solid var(--dh-border);margin-top:17px;padding-top:12px;
        font-size:.75rem;color:var(--dh-muted);}
    .st-key-public_features {margin-top:1rem;}
    .st-key-public_features [data-testid="stVerticalBlockBorderWrapper"] {height:100%;}
    .dh-feature-kicker {font-size:.74rem;color:var(--dh-accent);font-weight:700;letter-spacing:.055em;}
    .st-key-auth_card {background:white;border:1px solid var(--dh-border);border-radius:18px;
        padding:1.6rem;box-shadow:0 8px 26px rgba(23,43,66,.06);}
    .st-key-auth_card h1 {font-size:2rem;letter-spacing:-.035em;line-height:1.18;}
    [data-testid="stChatMessage"] {border-radius:16px;padding:1rem;border:1px solid #e7edf1;}
    [data-testid="stMetric"] {border:1px solid var(--dh-border);border-radius:14px;background:white;padding:14px;}
    div[data-testid="stButton"] button, div[data-testid="stFormSubmitButton"] button {
        border-radius:10px;min-height:2.65rem;font-weight:600;}
    [data-testid="stSidebar"] div[data-testid="stButton"] button {min-height:2.4rem;}
    div[data-testid="stChatInput"] {border-radius:16px;}
    @media(max-width:760px) {
        [data-testid="stMainBlockContainer"] {padding-top:4rem;padding-left:1rem;padding-right:1rem;}
        .st-key-public_hero {padding-top:.5rem;}
        .dh-preview {padding:16px;}
        .st-key-auth_card {padding:1rem;}
        .dh-brand-note {display:none;}
    }
    </style>""",unsafe_allow_html=True)

def brand():
    st.markdown("""<div class="dh-brand"><span class="dh-mark" aria-hidden="true">D</span>
    <div><div class="dh-brand-name">DataHelm AI</div><div class="dh-brand-note">Universal CSV intelligence</div></div></div>""",unsafe_allow_html=True)

def navigate(page):
    st.session_state["page"]=page

def nav_button(label,page,icon=None):
    st.button(label,key="nav_"+page,icon=icon,width="stretch",
              type="primary" if st.session_state.get("page")==page else "tertiary",
              on_click=navigate,args=(page,))

def public_nav():
    with st.container(key="public_nav"):
        logo,home,sign,join=st.columns([3.8,1,1,1.3],vertical_alignment="center")
        with logo:
            brand()
        with home:
            st.button("Home",key="nav_home",width="stretch",type="tertiary",on_click=navigate,args=("home",))
        with sign:
            st.button("Sign in",key="nav_login",width="stretch",type="tertiary",on_click=navigate,args=("login",))
        with join:
            st.button("Get started",key="nav_register",type="primary",width="stretch",on_click=navigate,args=("register",))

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
