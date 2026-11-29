"""The five-workspace shell must render every existing UI view."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


APP = str(Path(__file__).resolve().parents[2] / "app" / "Home.py")

VIEWS = {
    "Overview": ("Global education",),
    "Diagnosis": ("Country comparison", "Institution efficiency", "Research and skills"),
    "Budget & registry": ("Budget draft", "Institution registry", "Budget history"),
    "Optimize & circular": (
        "Project catalogue", "Resource reuse", "Portfolio", "Scenario lab",
    ),
    "Evidence & approval": ("Decision explanations", "Review and impact"),
}


@pytest.mark.parametrize(
    "workspace,view",
    [(workspace, view) for workspace, views in VIEWS.items() for view in views],
)
def test_unified_app_renders_each_view(workspace, view):
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.radio[0].set_value(workspace).run()
    app.sidebar.radio[1].set_value(view).run()

    assert not app.exception
    assert app.title[0].value == "EduMesh AI"
    assert "SIMULATED UI DEMO" in app.sidebar.warning[0].value


def test_demo_registry_snapshot_is_available_in_diagnosis():
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.radio[0].set_value("Budget & registry").run()
    app.sidebar.radio[1].set_value("Institution registry").run()
    app.sidebar.button[0].click().run()
    next(button for button in app.button if button.label == "Validate and create snapshot").click().run()

    assert app.session_state["context"]["snapshot_id"] == "DEMO-SNAPSHOT"
    app.sidebar.radio[0].set_value("Diagnosis").run()
    app.sidebar.radio[1].set_value("Institution efficiency").run()
    assert not app.exception
    assert any("Safe seat coverage" in metric.label for metric in app.metric)


def test_loaded_reference_scenario_is_visible_in_portfolio():
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.radio[0].set_value("Optimize & circular").run()
    app.sidebar.radio[1].set_value("Scenario lab").run()
    selector = next(box for box in app.selectbox if box.label == "Reference scenario")
    selector.set_value(selector.options[1]).run()
    next(button for button in app.button if button.label == "Load reference result").click().run()

    assert app.session_state["context"]["planning_preview_scenario"] == "capacity"
    app.sidebar.radio[1].set_value("Portfolio").run()
    assert not app.exception
    assert any(metric.label == "Policy points" and metric.value == "256" for metric in app.metric)
