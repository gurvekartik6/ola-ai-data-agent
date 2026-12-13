"""Dedicated public landing and account screens; no sidebar radio navigation."""
import streamlit as st
from api_client import request,ApiError
from ui import navigate,status_call

def landing():
    with st.container(key="public_hero"):
        left,right=st.columns([1.12,1],gap="large",vertical_alignment="center")
        with left:
            st.markdown('<div class="dh-eyebrow">INTELLIGENT CSV ANALYSIS</div>',unsafe_allow_html=True)
            st.title("Your data. Better questions. Clear answers.")
            st.write("Turn any supported CSV into an analytical workspace. Ask questions, understand patterns and explore results without writing SQL.")
            a,b=st.columns([1.4,1])
            a.button("Create your account",type="primary",width="stretch",icon=":material/arrow_forward:",
                     key="hero_register",on_click=navigate,args=("register",))
            b.button("Sign in",width="stretch",key="hero_login",on_click=navigate,args=("login",))
            st.caption("CSV uploads up to 20 MB · Account-owned datasets · Downloadable insights")
        with right:
            # Static example, deliberately separate from real workspace metrics.
            st.markdown("""<div class="dh-preview">
                <div class="dh-preview-head"><strong>DataHelm workspace</strong><span class="dh-demo">Illustrative example</span></div>
                <div class="dh-question">What is the total revenue by category?</div>
                <div class="dh-answer">Total revenue across the uploaded dataset</div>
                <div class="dh-total">48,000</div>
                <div class="dh-bar-row"><span>Category A</span><div class="dh-track"><div class="dh-fill" style="width:100%"></div></div><strong>24k</strong></div>
                <div class="dh-bar-row"><span>Category B</span><div class="dh-track"><div class="dh-fill" style="width:67%"></div></div><strong>16k</strong></div>
                <div class="dh-bar-row"><span>Category C</span><div class="dh-track"><div class="dh-fill" style="width:33%"></div></div><strong>8k</strong></div>
                <div class="dh-preview-footer">Query results · Charts · Structured findings</div>
                </div>""",unsafe_allow_html=True)
    with st.container(key="public_features"):
        st.divider()
        st.subheader("From CSV to insight in three steps")
        for col,kicker,title,description in zip(st.columns(3,gap="medium"),
                ["01 / IMPORT","02 / EXPLORE","03 / UNDERSTAND"],
                ["Upload your dataset","Ask your questions","Review your insights"],
                ["Discover columns and process every accepted record in chunks.",
                 "Analyze any supported domain with a dataset-specific conversation.",
                 "See calculated results, charts, data quality and exportable reports."]):
            with col:
                with st.container(border=True):
                    st.markdown(f'<div class="dh-feature-kicker">{kicker}</div>',unsafe_allow_html=True)
                    st.subheader(title)
                    st.write(description)
        st.caption("DataHelm AI · Universal CSV intelligence · Private account workspace")

def auth_screen(title,description):
    _,center,_=st.columns([1,1.65,1])
    with center:
        card=st.container(key="auth_card")
        with card:
            st.markdown('<div class="dh-eyebrow">YOUR DATA WORKSPACE</div>',unsafe_allow_html=True)
            st.title(title)
            st.write(description)
    return card

def login():
    with auth_screen("Welcome back","Sign in to your private data workspace."):
        with st.form("login",clear_on_submit=True):
            email=st.text_input("Email address",placeholder="name@example.com")
            password=st.text_input("Password",type="password")
            submit=st.form_submit_button("Sign in",type="primary",width="stretch")
        if submit:
            if not email.strip() or not password:
                st.warning("Enter your email and password.")
            else:
                try:
                    result=status_call("Signing in...",lambda:request("/api/auth/login",method="POST",loading=False,json={"email":email.strip(),"password":password}))
                    st.session_state.clear()
                    st.session_state["token"]=result["token"]
                    navigate("chat")
                    st.rerun()
                except ApiError as exc:
                    st.error(str(exc))
        a,b=st.columns(2)
        a.button("Forgot password?",type="tertiary",on_click=navigate,args=("forgot",))
        b.button("Create account",type="tertiary",on_click=navigate,args=("register",))

def register():
    with auth_screen("Create your account","Your datasets and conversations stay in your own workspace."):
        with st.form("register",clear_on_submit=True):
            name=st.text_input("Full name")
            email=st.text_input("Email address")
            password=st.text_input("Password (at least 12 characters)",type="password")
            confirm=st.text_input("Confirm password",type="password")
            invite=st.text_input("Registration code (if required)",type="password")
            submit=st.form_submit_button("Create account",type="primary",width="stretch")
        if submit:
            if not name.strip() or not email.strip() or len(password)<12 or password!=confirm:
                st.error("Enter your name, valid email and matching passwords of at least 12 characters.")
            else:
                try:
                    status_call("Creating your workspace...",lambda:request("/api/auth/register",method="POST",loading=False,json={"name":name.strip(),"email":email.strip(),"password":password,"invite_code":invite}))
                    st.session_state["notice"]="Your account is ready. Sign in to continue."
                    navigate("login")
                    st.rerun()
                except ApiError as exc:
                    st.error(str(exc))
        st.button("Already registered? Sign in",type="tertiary",on_click=navigate,args=("login",))

def forgot():
    with auth_screen("Forgot your password?","Request a one-time recovery code sent to your email."):
        with st.form("forgot"):
            email=st.text_input("Account email")
            submit=st.form_submit_button("Send recovery code",type="primary",width="stretch")
        if submit:
            try:
                result=status_call("Requesting recovery...",lambda:request("/api/auth/forgot",method="POST",loading=False,json={"email":email.strip()}))
                st.session_state["notice"]=result["message"]
                navigate("reset")
                st.rerun()
            except ApiError as exc:
                st.error(str(exc))
        st.button("I already have a code",on_click=navigate,args=("reset",),width="stretch")
        st.button("Back to sign in",type="tertiary",on_click=navigate,args=("login",))

def reset():
    with auth_screen("Reset password","Enter the recovery code and choose a new password."):
        with st.form("reset",clear_on_submit=True):
            email=st.text_input("Account email")
            code=st.text_input("One-time recovery code",type="password")
            password=st.text_input("New password (at least 12 characters)",type="password")
            confirm=st.text_input("Confirm new password",type="password")
            submit=st.form_submit_button("Reset password",type="primary",width="stretch")
        if submit:
            if password!=confirm or len(password)<12:
                st.error("Passwords must match and contain at least 12 characters.")
            else:
                try:
                    result=status_call("Resetting password...",lambda:request("/api/auth/reset",method="POST",loading=False,json={"email":email.strip(),"code":code.strip(),"password":password}))
                    st.session_state["notice"]=result["message"]
                    navigate("login")
                    st.rerun()
                except ApiError as exc:
                    st.error(str(exc))
        st.button("Back to sign in",type="tertiary",on_click=navigate,args=("login",))
