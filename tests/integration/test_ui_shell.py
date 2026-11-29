"""The public journey stays usable without a dataset upload."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.demo.portfolio_registry import demo_registry
from app.local_services import LocalServices
from edumesh.institutions import validate_registry


APP = str(Path(__file__).resolve().parents[2] / "app" / "Home.py")
PAGES = (
    "Home", "Education Intelligence", "Institution Intelligence",
    "Investment Intelligence", "Plan a Budget", "Recommended Allocation",
    "Resource Optimization", "Explain & Compare", "Review & Reports",
    "Data & Methodology",
)


def _click(app, label):
    return next(button for button in app.button if button.label == label).click().run()


def _complete_demo_plan():
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.radio[0].set_value("Plan a Budget").run()
    _click(app, "Continue to institutions →")
    _click(app, "Continue to needs →")
    _click(app, "Continue to funding rules →")
    _click(app, "Generate budget recommendation")
    return app


@pytest.mark.parametrize("page", PAGES)
def test_all_public_pages_render(page):
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception
    assert not app.error
    assert app.title[0].value == "EduMesh AI"
    assert "Simulated planning" in app.sidebar.info[0].value


def test_no_upload_demo_connects_registry_to_budget_and_reports():
    app = _complete_demo_plan()
    assert not app.exception
    assert not app.error
    assert app.sidebar.radio[0].value == "Recommended Allocation"
    context = app.session_state["context"]
    run = context["custom_scenario"]
    assert run["registry_snapshot_id"] == context["snapshot_id"]
    assert len(run["selected_institution_ids"]) == 6
    assert run["problem"]["budget"]["salary"] == 550_000_000
    assert run["result"]["verified"]
    assert run["result"]["points"] == 261
    assert not run["missing_evidence"]
    for page in PAGES:
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception
        assert not app.error


def test_shortfall_blocks_wizard_progress():
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.radio[0].set_value("Plan a Budget").run()
    next(box for box in app.number_input if box.label.startswith("Total budget")).set_value(60.0)
    _click(app, "Continue to institutions →")
    assert app.session_state["wizard_step"] == 0
    assert any("Protected costs exceed" in error.value for error in app.error)
    assert "custom_scenario" not in app.session_state["context"]


def test_result_pages_require_a_fresh_linked_run():
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.radio[0].set_value("Recommended Allocation").run()
    assert any("Generate a current recommendation" in warning.value for warning in app.warning)
    assert not app.exception


def test_legacy_session_snapshot_is_rebuilt_before_wizard_uses_planning_role():
    old = validate_registry(demo_registry())
    for row in old["records"]["institutions"]:
        row.pop("planning_role")
        row.pop("source_id")
    old["records"].pop("assets")
    app = AppTest.from_file(APP, default_timeout=30)
    app.session_state["context"] = {
        "snapshot_id": old["snapshot_id"],
        "validated_snapshots": {old["snapshot_id"]: old},
        "validated_records": demo_registry(),
        "demo_registry_loaded": True,
        "planning_preview_scenario": "custom",
        "custom_scenario": {"stale": True},
    }
    app.run()
    app.sidebar.radio[0].set_value("Plan a Budget").run()
    _click(app, "Continue to institutions →")
    assert not app.exception
    assert not app.error
    context = app.session_state["context"]
    assert context["snapshot_id"] != old["snapshot_id"] or (
        "planning_role" in context["validated_snapshots"][context["snapshot_id"]]
        ["records"]["institutions"][0]
    )
    assert "custom_scenario" not in context
    assert app.session_state["wizard_step"] == 1


def test_resource_page_handles_unknown_asset_stock():
    context = {}
    service = LocalServices(context)
    tables = demo_registry()
    tables["assets"] = []
    snapshot = service.validate_registry(tables)
    context["snapshot_id"] = snapshot["snapshot_id"]
    selected = [row["institution_id"] for row in snapshot["records"]["institutions"]]
    service.solve_registry_plan(
        selected_ids=selected, total_crore=100, protected_crore=10,
        commitments_crore=0, reserve_crore=5, supplemental_inputs={},
        floors={"primary": 3, "secondary": 4, "college": 2, "tvet": 2, "higher": 4},
        caps={"higher": 8},
    )
    app = AppTest.from_file(APP, default_timeout=30)
    app.session_state["context"] = context
    app.run()
    app.sidebar.radio[0].set_value("Resource Optimization").run()
    assert not app.exception
    assert not app.error
    assert any(metric.label == "Compatible surplus" and metric.value == "UNKNOWN"
               for metric in app.metric)
