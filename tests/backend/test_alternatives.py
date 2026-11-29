"""The three officer options are distinct, feasible, and auditable."""

from app.demo.portfolio_registry import demo_registry
from app.local_services import LocalServices
from edumesh.alternatives import top_alternatives
from edumesh.audit import record_review
from edumesh.institutions import validate_registry
from edumesh.optimizer import verify_solution
from edumesh.registry_planning import run_registry_plan


def _run():
    snapshot = validate_registry(demo_registry())
    selected = [row["institution_id"] for row in snapshot["records"]["institutions"]]
    return run_registry_plan(snapshot, selected)


def test_three_best_one_change_alternatives_are_distinct_and_verified():
    run = _run()
    options = top_alternatives(run["problem"], run["result"])
    assert len(options) == 3
    assert len({tuple(option["result"]["selected"]) for option in options}) == 3
    assert all(option["result"]["verified"] for option in options)
    assert all(option["result"]["points"] <= run["result"]["points"] for option in options)
    assert [option["result"]["points"] for option in options] == sorted(
        (option["result"]["points"] for option in options), reverse=True)
    for option in options:
        assert verify_solution(run["problem"], option["result"],
                               force=option["force"], exclude=option["exclude"]) == []


def test_selected_alternative_flows_to_review_and_report(tmp_path):
    context = {}
    service = LocalServices(context)
    snapshot = service.ensure_demo_registry()
    selected = [row["institution_id"] for row in snapshot["records"]["institutions"]]
    base = service.solve_registry_plan(
        selected_ids=selected, total_crore=100, protected_crore=10,
        commitments_crore=0, reserve_crore=5, supplemental_inputs={},
        floors={"primary": 3, "secondary": 4, "college": 2, "tvet": 2, "higher": 4},
        caps={"higher": 8},
    )
    context["chosen_plan"] = 1
    active = service.active_run()
    assert active["result"]["selected"] == base["alternatives"][0]["result"]["selected"]
    assert service.current_plan("custom")["result"]["points"] == active["result"]["points"]
    assert service.planning_fixture()["custom"]["result"]["points"] == active["result"]["points"]
    receipt = record_review(
        problem=active["problem"], result=active["result"],
        snapshot_id=active["registry_snapshot_id"], reviewer="Test officer",
        reason="Reviewed alternative", force=active["force"],
        exclude=active["exclude"], db_path=tmp_path / "reviews.sqlite3",
    )
    assert receipt["status"] == "HUMAN_REVIEW_RECORDED"
    session_receipt = service.record_review("custom", "Demo reviewer", "Reviewed the exact option")
    assert session_receipt["status"] == "HUMAN_REVIEW_RECORDED"
    assert len(service.review_history()) == 1
    assert LocalServices({}).review_history() == []


def test_officer_project_is_scored_bound_to_an_institution_and_optimized():
    snapshot = validate_registry(demo_registry())
    selected = [row["institution_id"] for row in snapshot["records"]["institutions"]]
    proposal = {
        "id": "USER-A01", "name": "Repair school library", "institution_id": "DEMO-P01",
        "category": "teaching", "cost": 10_000_000, "need_percent": 100,
        "equity": 6, "resource": 5, "readiness": 5, "evidence": 4,
        "source_id": "LOCAL-INSPECTION-2026",
    }
    run = run_registry_plan(snapshot, selected, custom_projects=[proposal])
    project = next(row for row in run["problem"]["projects"] if row["id"] == "USER-A01")
    assert project["institution_ids"] == ["DEMO-P01"]
    assert project["points"] == 30
    assert project["eligible"]
    assert "USER-A01" in run["result"]["selected"]
    assert run["result"]["verified"]


def test_unready_officer_idea_stays_visible_but_unfunded():
    snapshot = validate_registry(demo_registry())
    selected = [row["institution_id"] for row in snapshot["records"]["institutions"]]
    proposal = {
        "id": "USER-A01", "name": "Possible library repair", "institution_id": "DEMO-P01",
        "category": "teaching", "cost": 10_000_000, "need_percent": 60,
        "equity": 4, "resource": 3, "readiness": 1, "evidence": 1,
        "source_id": "PRELIMINARY-NOTE",
    }
    run = run_registry_plan(snapshot, selected, custom_projects=[proposal])
    project = next(row for row in run["problem"]["projects"] if row["id"] == "USER-A01")
    assert project["eligibility_status"] == "NEEDS_VERIFICATION"
    assert "USER-A01" not in run["result"]["selected"]
