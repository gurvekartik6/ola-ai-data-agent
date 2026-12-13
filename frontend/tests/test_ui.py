"""Smoke-test public navigation without external services."""
from pathlib import Path
import sys
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

def test_public_navigation():
    app = AppTest.from_file(str(ROOT / "streamlit_app.py")).run()
    assert not app.exception
    assert app.title[0].value == "DataHelm AI"
    for page, title in [("Sign in","Welcome back"), ("Register","Create your account"), ("Forgot password","Forgot your password?"), ("Reset password","Reset password")]:
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception
        assert app.title[0].value == title
