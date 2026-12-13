"""Check public routes and chat-first UI with a mocked backend."""
from pathlib import Path
import sys
from streamlit.testing.v1 import AppTest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def test_public_navigation():
    app=AppTest.from_file(str(ROOT/"streamlit_app.py")).run()
    assert not app.exception
    assert app.title[0].value=="Your data. Better questions. Clear answers."
    for key,title in [("nav_login","Welcome back"),("nav_register","Create your account")]:
        app.button(key=key).click().run()
        assert not app.exception
        assert app.title[0].value==title
    app.button(key="nav_login").click().run()
    next(b for b in app.button if b.label=="Forgot password?").click().run()
    assert not app.exception
    assert app.title[0].value=="Forgot your password?"
    next(b for b in app.button if b.label=="I already have a code").click().run()
    assert not app.exception
    assert app.title[0].value=="Reset password"
    assert len(app.radio)==0

def test_authenticated_chat_empty_state(monkeypatch):
    import api_client
    import views.workspace
    def fake(path,**kwargs):
        if path=="/api/auth/me":
            return {"name":"Example"}
        if path in {"/api/datasets","/api/conversations"}:
            return []
        if path=="/api/ai/config":
            return {"provider":"builtin","model":None}
        raise AssertionError(path)
    monkeypatch.setattr(api_client,"request",fake)
    monkeypatch.setattr(views.workspace,"request",fake)
    app=AppTest.from_file(str(ROOT/"streamlit_app.py"))
    app.session_state["token"]="test-session"
    app.run()
    assert not app.exception
    assert app.title[0].value=="What would you like to analyze?"
    assert any(b.label=="New chat" for b in app.sidebar.button)
    assert any(b.label=="Upload CSV" for b in app.button)
    assert len(app.radio)==0

def test_landing_actions_and_single_navbar():
    app=AppTest.from_file(str(ROOT/"streamlit_app.py")).run()
    assert not app.exception
    assert sum(b.key=="nav_home" for b in app.button)==1
    assert sum(b.key=="nav_login" for b in app.button)==1
    assert any("Illustrative example" in m.value for m in app.markdown)
    app.button(key="hero_register").click().run()
    assert not app.exception
    assert app.title[0].value=="Create your account"
    app.button(key="nav_home").click().run()
    assert not app.exception
    app.button(key="hero_login").click().run()
    assert not app.exception
    assert app.title[0].value=="Welcome back"
