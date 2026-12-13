"""Smoke-test public navigation without external services."""
from pathlib import Path
import sys
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

def test_public_landing():
    app = AppTest.from_file(str(ROOT / "streamlit_app.py")).run()
    assert not app.exception
    assert app.title[0].value == "DataHelm AI"
    app.sidebar.radio[0].set_value("Sign in").run()
    assert not app.exception
    assert app.title[0].value == "Sign in to your workspace"
