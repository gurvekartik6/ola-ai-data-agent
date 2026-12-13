"""Account profile and session information."""
import streamlit as st
from api_client import request, ApiError

def account(token):
    st.title("Your account")
    try:
        user = request("/api/auth/me", token=token)
    except ApiError as exc:
        st.error(str(exc))
        return
    with st.container(border=True):
        st.subheader("Profile")
        st.caption("Full name")
        st.text(user["name"])
        st.caption("Email address")
        st.text(user["email"])
    with st.container(border=True):
        st.subheader("Security")
        st.caption("Current session expires")
        st.text(user["expires_at"])
    st.info("To change your password, sign out and use Forgot password. Resetting your password revokes all current sessions.")
