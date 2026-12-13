from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from support.config import settings


def element(elements, label):
    return next(item for item in elements if item.label == label)


@pytest.fixture
def app(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{(tmp_path / 'ui.db').as_posix()}")
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("AUTH_MODE", "demo")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("TEAM_ACCESS_KEY", "")
    settings.cache_clear()
    st.cache_resource.clear()
    yield AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py", default_timeout=20).run()
    st.cache_resource.clear()
    settings.cache_clear()


def test_all_views_render_without_credentials(app):
    assert not app.exception
    for view in ["Ticket queue", "Assistant", "Workspace guide", "Overview"]:
        app.radio[0].set_value(view).run()
        assert not app.exception, [error.message for error in app.exception]
    app.radio[0].set_value("Assistant").run()
    assert app.chat_input[0].disabled


def test_create_and_resolve_ticket_in_ui(app):
    element(app.button, "＋ New ticket").click().run()
    assert not app.exception
    element(app.text_input, "Subject").set_value("Dashboard login fails")
    element(app.text_area, "Description").set_value("I cannot log into the customer dashboard.")
    element(app.text_input, "Requester name").set_value("Alex")
    element(app.button, "Create ticket").click().run()
    assert not app.exception
    assert app.metric[0].value == "1"
    element(app.button, "View details").click().run()
    assert not app.exception
    element(app.selectbox, "Status").set_value("Resolved")
    element(app.button, "Save changes").click().run()
    assert not app.exception
    assert app.metric[3].value == "1"
    app.radio[0].set_value("Ticket queue").run()
    assert not app.exception and len(app.dataframe) == 1


def test_validation_in_create_form(app):
    element(app.button, "＋ New ticket").click().run()
    element(app.button, "Create ticket").click().run()
    assert not app.exception
    assert len(app.error) == 1


def test_oidc_gate_prevents_anonymous_database_views(app, monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "oidc")
    app.run()
    assert not app.exception
    assert element(app.button, "Sign in") is not None
    assert len(app.metric) == 0
