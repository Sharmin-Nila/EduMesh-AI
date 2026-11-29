"""The guided journey and advanced detail screens must stay usable."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


APP = str(Path(__file__).resolve().parents[2] / "app" / "Home.py")

PAGES = ("Start here", "Plan inputs", "Budget distribution", "Explain choices")
DETAILS = (
    "Global education trends", "Country comparison and model checks",
    "Institution registry", "Local efficiency and metric definitions",
    "Research and skills", "Budget history coverage", "Project catalogue",
    "Resource reuse", "Portfolio details", "Scenario comparison",
    "Decision evidence", "Review and impact tracking", "Budget arithmetic",
)


@pytest.mark.parametrize("page", PAGES)
def test_guided_pages_render(page):
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception
    assert app.title[0].value == "EduMesh AI"
    assert "Fictional planning inputs" in app.sidebar.warning[0].value


@pytest.mark.parametrize("detail", DETAILS)
def test_advanced_detail_pages_render(detail):
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.radio[0].set_value("Data & methods").run()
    app.sidebar.selectbox[0].set_value(detail).run()
    assert not app.exception


def test_registry_snapshot_is_available_in_diagnosis():
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.radio[0].set_value("Data & methods").run()
    app.sidebar.selectbox[0].set_value("Institution registry").run()
    app.sidebar.button[0].click().run()
    next(button for button in app.button if button.label == "Validate and create snapshot").click().run()

    assert app.session_state["context"]["snapshot_id"].startswith("SNAP-")
    app.sidebar.selectbox[0].set_value("Local efficiency and metric definitions").run()
    assert not app.exception
    assert any("Safe seat coverage" in metric.label for metric in app.metric)


def test_input_change_recalculates_complete_budget_distribution():
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.radio[0].set_value("Plan inputs").run()
    next(box for box in app.number_input if box.label.startswith("Total budget")).set_value(95.0)
    next(box for box in app.number_input if box.label == "Rural safe seats").set_value(1050)
    next(button for button in app.button if button.label.startswith("Calculate allocation")).click().run()

    assert app.sidebar.radio[0].value == "Budget distribution"
    assert app.session_state["context"]["planning_preview_scenario"] == "custom"
    assert not app.exception
    values = {metric.label: metric.value for metric in app.metric}
    assert values["Total budget"] == "95.00 cr"
    assert values["Protected costs"] == "70.00 cr"
    assert values["Selected projects"] == "24.98 cr"
    assert values["Unallocated"] == "0.02 cr"


def test_protected_cost_shortfall_stays_on_inputs():
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.radio[0].set_value("Plan inputs").run()
    next(box for box in app.number_input if box.label.startswith("Total budget")).set_value(60.0)
    next(button for button in app.button if button.label.startswith("Calculate allocation")).click().run()
    assert app.sidebar.radio[0].value == "Plan inputs"
    assert app.session_state["context"]["planning_preview_scenario"] == "baseline"
    assert any("Total budget must cover" in error.value for error in app.error)
