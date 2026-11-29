"""Integration checks for the active six-section, one-page officer workflow."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.demo.portfolio_registry import demo_registry
from app.local_services import LocalServices
from edumesh.institutions import validate_registry

APP = str(Path(__file__).resolve().parents[2] / "app" / "Home.py")
SECTIONS = (
    ("Overview", "overview"),
    ("Global Insights", "global_insights"),
    ("Local Planning", "local_planning"),
    ("Recommendation", "recommendation"),
    ("Explain & Compare", "explain_compare"),
    ("Reports & Methods", "reports_methods"),
)


def _click(app, label):
    return next(button for button in app.button if button.label == label).click().run()


def _field(app, kind, label):
    return next(widget for widget in getattr(app, kind) if widget.label == label)


def _demo_plan():
    app = AppTest.from_file(APP, default_timeout=45).run()
    _click(app, "Local Planning")
    _click(app, "Generate recommendation →")
    return app


@pytest.mark.parametrize("label,section", SECTIONS)
def test_each_main_section_renders_without_error(label, section):
    app = AppTest.from_file(APP, default_timeout=45).run()
    _click(app, label)
    assert not app.exception
    assert not app.error
    assert app.session_state["em_active_section"] == section


def test_global_insight_sections_render_without_plan():
    app = AppTest.from_file(APP, default_timeout=45).run()
    _click(app, "Global Insights")
    for label in ("Global Map", "Country Comparison", "Education Challenges", "Data Coverage"):
        _click(app, label)
        assert not app.exception
        assert not app.error


def test_one_page_demo_reaches_verified_recommendation_and_report():
    app = _demo_plan()
    assert not app.exception
    assert not app.error
    assert app.session_state["em_active_section"] == "recommendation"
    context = app.session_state["context"]
    run = context["custom_scenario"]
    assert run["registry_snapshot_id"] == context["snapshot_id"]
    assert len(run["selected_institution_ids"]) == 6
    assert run["problem"]["budget"]["salary"] == 550_000_000
    assert run["result"]["verified"]
    assert run["result"]["points"] == 261
    assert run["result"]["spent"] == 289_800_000
    assert len(run["alternatives"]) >= 2

    # Streamlit's AppTest retains an unmounted multiselect after st.rerun.
    # A new test client with the same session context exercises the result pages.
    result_app = AppTest.from_file(APP, default_timeout=45)
    result_app.session_state["context"] = context
    app = result_app.run()
    _click(app, "Recommendation")

    for label in ("Summary", "Projects Funded", "Deferred & Unfunded", "Sustainability & Reuse (SDG 12)"):
        _click(app, label)
        assert not app.exception
        assert not app.error

    _click(app, "Explain & Compare")
    for label in ("Why This Recommendation", "Why Not Other Options", "Scenario Comparison", "Assumptions & Limitations"):
        _click(app, label)
        assert not app.exception
        assert not app.error

    _click(app, "Reports & Methods")
    for label in ("Metric Library (35)", "Models & Methods", "Data Sources", "Review & Export"):
        _click(app, label)
        assert not app.exception
        assert not app.error
    next(widget for widget in app.text_input if widget.label.startswith("Reviewer label")).set_value("Policy Reviewer")
    _field(app, "text_area", "Review rationale").set_value("Checked budget accounting and constraints")
    _click(app, "Record human review")
    assert not app.exception
    assert not app.error
    assert len(LocalServices(app.session_state["context"]).review_history()) == 1


def test_protected_budget_shortfall_is_blocked_on_same_page():
    app = AppTest.from_file(APP, default_timeout=45).run()
    _click(app, "Local Planning")
    next(widget for widget in app.number_input if widget.label.startswith("Total budget")).set_value(60.0).run()
    _click(app, "Generate recommendation →")
    assert not app.exception
    assert any("Protected costs exceed" in error.value for error in app.error)
    assert "custom_scenario" not in app.session_state["context"]


def test_result_empty_state_prompts_planning():
    app = AppTest.from_file(APP, default_timeout=45).run()
    _click(app, "Recommendation")
    assert not app.exception
    assert any(button.label == "Try guided example" for button in app.button)


def test_legacy_snapshot_is_rebuilt_on_planning_page():
    old = validate_registry(demo_registry())
    for row in old["records"]["institutions"]:
        row.pop("planning_role")
        row.pop("source_id")
    old["records"].pop("assets")
    app = AppTest.from_file(APP, default_timeout=45)
    app.session_state["context"] = {
        "snapshot_id": old["snapshot_id"],
        "validated_snapshots": {old["snapshot_id"]: old},
        "validated_records": demo_registry(),
        "demo_registry_loaded": True,
        "custom_scenario": {"stale": True},
    }
    app.run()
    _click(app, "Local Planning")
    assert not app.exception
    assert not app.error
    context = app.session_state["context"]
    assert "planning_role" in context["validated_snapshots"][context["snapshot_id"]]["records"]["institutions"][0]
    assert "custom_scenario" not in context


def test_self_reported_global_plan_and_local_idea():
    app = AppTest.from_file(APP, default_timeout=45).run()
    _click(app, "Local Planning")
    app.radio[0].set_value("own").run()
    _field(app, "text_input", "Plan name").set_value("Kenya District Pilot").run()
    _field(app, "text_input", "Fiscal year (YYYY-YY)").set_value("2027-28").run()
    _field(app, "selectbox", "Country or territory").set_value("KEN").run()
    _field(app, "selectbox", "Budget currency").set_value("USD").run()
    _field(app, "selectbox", "Amount scale").set_value("million").run()
    _field(app, "text_input", "Institution name").set_value("Rift Valley Primary School")
    _field(app, "text_input", "District or service area").set_value("Nakuru")
    _click(app, "+ Add institution")
    assert not app.exception
    assert not app.error
    _field(app, "text_input", "Investment action").set_value("Repair library roof")
    _field(app, "text_input", "Evidence note / record ID").set_value("District inspection 2026")
    _field(app, "selectbox", "Strength of need").set_value("Urgent need")
    _field(app, "selectbox", "Equity priority").set_value("Strong equity priority")
    _field(app, "selectbox", "Delivery readiness").set_value("Ready to start")
    _field(app, "selectbox", "Evidence documentation").set_value("Checked local records")
    _click(app, "+ Add investment idea")
    _field(app, "checkbox", "I reviewed the need and delivery assumptions for this plan").set_value(True).run()
    _field(app, "checkbox", "I reviewed candidate project costs and funding rules").set_value(True).run()
    _click(app, "Generate recommendation →")
    assert not app.exception
    assert not app.error
    run = app.session_state["context"]["custom_scenario"]
    assert run["scenario_origin"] == "USER_ENTERED"
    assert run["problem"]["country_code"] == "KEN"
    assert run["problem"]["currency"] == "USD"
    assert run["problem"]["fiscal_year"] == "2027-28"
    assert run["result"]["verified"]
    assert "USER-A01" in run["result"]["selected"]


def test_complete_local_budget_case_reconciles_protected_funds():
    app = AppTest.from_file(APP, default_timeout=45).run()
    _click(app, "Local Planning")
    app.radio[0].set_value("own").run()
    _field(app, "text_input", "Plan name").set_value("North District 2027-28").run()
    _field(app, "text_input", "Fiscal year (YYYY-YY)").set_value("2027-28").run()
    next(w for w in app.number_input if w.label.startswith("Total budget")).set_value(20.0).run()
    next(w for w in app.number_input if w.label.startswith("Other protected costs")).set_value(2.0).run()
    next(w for w in app.number_input if w.label.startswith("Existing commitments")).set_value(1.0).run()
    next(w for w in app.number_input if w.label.startswith("Emergency reserve")).set_value(1.0).run()
    _field(app, "text_input", "Institution name").set_value("North Primary School")
    _field(app, "text_input", "District or service area").set_value("Rajshahi")
    _click(app, "+ Add institution")
    next(w for w in app.number_input if w.label.startswith("Primary learners meeting")).set_value(45).run()
    _field(app, "text_input", "Investment action").set_value("Repair library roof")
    _field(app, "text_input", "Evidence note / record ID").set_value("District inspection 2026")
    _field(app, "selectbox", "Strength of need").set_value("Urgent need")
    _field(app, "selectbox", "Equity priority").set_value("Strong equity priority")
    _field(app, "selectbox", "Delivery readiness").set_value("Ready to start")
    _field(app, "selectbox", "Evidence documentation").set_value("Checked local records")
    _click(app, "+ Add investment idea")
    _field(app, "checkbox", "I reviewed the need and delivery assumptions for this plan").set_value(True).run()
    _field(app, "checkbox", "I reviewed candidate project costs and funding rules").set_value(True).run()
    _click(app, "Generate recommendation →")
    assert not app.exception
    assert not app.error
    run = app.session_state["context"]["custom_scenario"]
    assert run["result"]["verified"]
    assert run["problem"]["budget"] == {
        "total": 200_000_000, "salary": 20_000_000, "protected": 20_000_000,
        "commitments": 10_000_000, "reserve": 10_000_000,
    }
    assert run["result"]["selected"] == ["A02", "A03", "USER-A01"]
    assert run["result"]["spent"] == 80_000_000
    assert run["result"]["points"] == 70
    assert run["selected_institution_ids"] == ["USER-001"]
    assert run["inputs"]["primary_proficiency"] == 45
    assert "USER-A01" in run["result"]["selected"]


def test_missing_stock_stays_unknown_in_resource_page():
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
    app = AppTest.from_file(APP, default_timeout=45)
    app.session_state["context"] = context
    app.run()
    _click(app, "Recommendation")
    _click(app, "Sustainability & Reuse (SDG 12)")
    assert not app.exception
    assert not app.error
    assert any("UNKNOWN" in md.value for md in app.markdown)
