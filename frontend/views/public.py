"""Public landing page and individual account authentication."""
import streamlit as st
from api_client import request, ApiError

def landing():
    st.title("DataHelm AI")
    st.subheader("Ask questions about any CSV dataset.")
    st.write("Upload a CSV from any domain, automatically discover its columns, and analyze every accepted record through a private data workspace.")
    a, b, c = st.columns(3)
    a.info("SQL intelligence\n\nNatural-language analytics across all uploaded chunks.")
    b.info("Data quality\n\nInspect datasets and identify missing values.")
    c.info("Personal workspace\n\nKeep your analysis history organized and private.")
    st.divider()
    st.subheader("How it works")
    st.write("Create an account, upload a CSV, select your dataset, ask a question, review the generated SQL and save your analysis.")
    st.caption("DataHelm AI · Universal CSV intelligence")

def login():
    st.title("Welcome back")
    st.write("Sign in with your email and password.")
    with st.form("login", clear_on_submit=True):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        submit = st.form_submit_button("Sign in", type="primary")
    if submit:
        try:
            with st.spinner("Signing in..."):
                result = request("/api/auth/login", method="POST", json={"email": email.strip(), "password": password})
            st.session_state.clear()
            st.session_state["token"] = result["token"]
            st.rerun()
        except ApiError as exc:
            st.error(str(exc))

def register():
    st.title("Create your account")
    with st.form("register", clear_on_submit=True):
        name = st.text_input("Full name")
        email = st.text_input("Email")
        password = st.text_input("Password (at least 12 characters)", type="password")
        confirm = st.text_input("Confirm password", type="password")
        invite = st.text_input("Registration code (if required)", type="password")
        submit = st.form_submit_button("Create account", type="primary")
    if submit:
        if not name.strip() or not email.strip() or len(password) < 12 or password != confirm:
            st.error("Enter your name, valid email and matching passwords of at least 12 characters.")
            return
        try:
            with st.spinner("Creating account..."):
                request("/api/auth/register", method="POST", json={"name": name.strip(), "email": email.strip(), "password": password, "invite_code": invite})
            st.success("Account created. Select Sign in to continue.")
        except ApiError as exc:
            st.error(str(exc))

def forgot():
    st.title("Forgot your password?")
    st.write("Request a one-time recovery code by email.")
    with st.form("forgot"):
        email = st.text_input("Account email")
        submit = st.form_submit_button("Send recovery code", type="primary")
    if submit:
        try:
            with st.spinner("Requesting recovery..."):
                result = request("/api/auth/forgot", method="POST", json={"email": email.strip()})
            st.success(result["message"])
            st.info("Open Reset password after receiving the code.")
        except ApiError as exc:
            st.error(str(exc))

def reset():
    st.title("Reset password")
    with st.form("reset", clear_on_submit=True):
        email = st.text_input("Account email")
        code = st.text_input("One-time recovery code", type="password")
        password = st.text_input("New password (at least 12 characters)", type="password")
        confirm = st.text_input("Confirm new password", type="password")
        submit = st.form_submit_button("Reset password", type="primary")
    if submit:
        if password != confirm or len(password) < 12:
            st.error("Passwords must match and contain at least 12 characters.")
            return
        try:
            result = request("/api/auth/reset", method="POST", json={"email": email.strip(), "code": code.strip(), "password": password})
            st.success(result["message"])
        except ApiError as exc:
            st.error(str(exc))
