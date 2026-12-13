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
    st.text("Name: " + user["name"])
    st.text("Email: " + user["email"])
    st.text("Session expires: " + user["expires_at"])
    st.info("To change your password, sign out and use Forgot password. Resetting your password revokes all current sessions.")
