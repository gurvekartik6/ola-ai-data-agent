"""Dedicated public landing and account screens; no sidebar radio navigation."""
import streamlit as st
from api_client import request,ApiError
from ui import navigate,status_call

def landing():
    left,right=st.columns([1.25,1],gap="large")
    with left:
        st.caption("CSV INTELLIGENCE · PRIVATE WORKSPACE")
        st.title("Your data. Better questions. Clear answers.")
        st.write("Turn any supported CSV into a searchable analytical workspace. Discover its structure, explore results, and retain your conversations.")
        a,b=st.columns(2)
        a.button("Create your account",type="primary",width="stretch",on_click=navigate,args=("register",))
        b.button("Sign in",width="stretch",on_click=navigate,args=("login",))
    with right:
        with st.container(border=True):
            st.caption("HOW DATAHELM WORKS")
            st.subheader("01  Upload")
            st.write("Discover columns and process every accepted CSV record.")
            st.subheader("02  Ask")
            st.write("Query your dataset in a private conversation.")
            st.subheader("03  Understand")
            st.write("Review structured findings, charts and downloadable reports.")
    st.divider()
    for col,title,description in zip(st.columns(3),["Dataset independence","Evidence-based analytics","Personal workspace"],[
        "No required business schema or static sample database.",
        "Calculations run on the complete accepted dataset.",
        "Keep your datasets and conversation history under your account."]):
        with col:
            with st.container(border=True):
                st.subheader(title)
                st.write(description)
    st.caption("DataHelm AI · Universal CSV intelligence")

def auth_screen(title,description):
    _,center,_=st.columns([1,2,1])
    with center:
        st.caption("DATAHELM AI  /  ACCOUNT")
        st.title(title)
        st.write(description)
    return center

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
