"""Synthetic Streamlit checks for UI imports and shareable default-card state."""

import ast
from pathlib import Path
from types import SimpleNamespace

import c9_timeout
from streamlit.testing.v1 import AppTest
from c9_timeout.ui import is_first_visit

APP_FILE = Path(__file__).parents[1] / "app.py"


def test_app_imports_helpers_from_the_ui_submodule_directly():
    tree = ast.parse(APP_FILE.read_text(encoding="utf-8"))
    ui_imports = [node for node in ast.walk(tree)
                  if isinstance(node, ast.ImportFrom) and node.module == "c9_timeout.ui"]

    assert any({alias.name for alias in node.names} >= {"copy_link_button", "default_sample_scenario"}
               for node in ui_imports)


def test_stale_parent_ui_attribute_keeps_default_and_shared_card_rendering(monkeypatch):
    monkeypatch.setattr(c9_timeout, "ui", SimpleNamespace(), raising=False)
    app = AppTest.from_string("""
import streamlit as st
from c9_timeout.ui import copy_link_button, default_sample_scenario

scenarios = [{"mode": "self", "team_id": "c9gc", "map": "Lotus", "side": "attacker",
              "buy": "Full buy"}]
sample = default_sample_scenario(scenarios, {"c9gc": "Cloud9 GC"})
team = st.query_params.get("team", sample["team_id"])
map_name = st.query_params.get("map", sample["map"].casefold())
side = st.query_params.get("side", sample["side"])
st.markdown(f"{team}|{map_name}|{side}")
params = {"mode": "self", "team": team, "map": map_name, "side": side,
          "buy": "Full buy", "lang": "en"}
st.html(copy_link_button(params, "Copy link", "Copied", "Failed"), unsafe_allow_javascript=True)
""")

    app.run()
    assert not app.exception
    assert "c9gc|lotus|attacker" in [element.value for element in app.markdown]
    assert "copy-card-link" in app.html[0].value
    assert "mode=self" in app.html[0].value and "navigator.clipboard.writeText" in app.html[0].value

    app.query_params.update({"team": "sentinels", "map": "icebox", "side": "defender"})
    app.run()

    assert not app.exception
    assert "sentinels|icebox|defender" in [element.value for element in app.markdown]
    assert "team=sentinels" in app.html[0].value and "map=icebox" in app.html[0].value


def test_language_only_url_keeps_default_sample_on_first_visit():
    assert is_first_visit({"lang": "en"}, {})
    assert is_first_visit({"lang": "es"}, {})
    assert is_first_visit({"mode": "self", "lang": "es"}, {})
    for key in ("team", "map", "side", "buy"):
        assert not is_first_visit({key: "selected"}, {})
    assert not is_first_visit({"lang": "es"}, {"started": True})