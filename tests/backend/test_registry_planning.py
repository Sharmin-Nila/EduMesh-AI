"""Selected registry facts must reach the optimizer and retain provenance."""

from app.demo.portfolio_registry import demo_registry
from edumesh.institutions import validate_registry
from edumesh.optimizer import verify_solution
from edumesh.registry_planning import run_registry_plan


def _snapshot(**options):
    result = validate_registry(demo_registry(**options))
    assert result["status"] == "VALID"
    return result


def _all_ids(snapshot):
    return [row["institution_id"] for row in snapshot["records"]["institutions"]]


def _project(run, project_id):
    return next(row for row in run["problem"]["projects"] if row["id"] == project_id)


def test_full_demo_registry_drives_verified_budget_and_resources():
    snapshot = _snapshot()
    run = run_registry_plan(snapshot, _all_ids(snapshot))
    assert run["result"]["status"] == "OPTIMAL"
    assert run["result"]["verified"]
    assert verify_solution(run["problem"], run["result"]) == []
    assert run["result"]["points"] == 261
    assert run["result"]["spent"] == 289_800_000
    assert run["problem"]["budget"]["salary"] == snapshot["payroll_bdt"] == 550_000_000
    assert run["registry_snapshot_id"] == run["problem"]["registry_snapshot_id"]
    assert run["inputs"]["rural_seats"] == 700
    assert run["inputs"]["stock"] == 250
    assert _project(run, "A02")["institution_ids"] == ["DEMO-P01"]
    assert not run["missing_evidence"]


def test_changed_registry_capacity_changes_version_and_eligibility():
    before = _snapshot()
    after = _snapshot(rural_safe_seats=1050)
    old = run_registry_plan(before, _all_ids(before))
    new = run_registry_plan(after, _all_ids(after))
    assert before["snapshot_id"] != after["snapshot_id"]
    assert old["result"]["input_hash"] != new["result"]["input_hash"]
    assert _project(old, "A02")["eligible"]
    assert not _project(new, "A02")["eligible"]
    assert new["result"]["verified"]
    assert new["result"]["points"] == 256


def test_institution_selection_changes_salary_and_blocks_unlinked_projects():
    snapshot = _snapshot()
    selected = [pid for pid in _all_ids(snapshot) if pid != "DEMO-P01"]
    run = run_registry_plan(snapshot, selected)
    assert run["problem"]["budget"]["salary"] == 470_000_000
    assert run["inputs"]["rural_demand"] is None
    assert run["input_provenance"]["rural_demand"] == "MISSING"
    assert not _project(run, "A01")["eligible"]
    assert not _project(run, "A02")["eligible"]
    assert run["result"]["verified"]


def test_missing_demand_does_not_inherit_reference_case_value():
    tables = demo_registry()
    tables["institutions"][0]["school_age_demand"] = ""
    snapshot = validate_registry(tables)
    assert snapshot["status"] == "VALID"
    run = run_registry_plan(snapshot, _all_ids(snapshot))
    assert run["inputs"]["rural_demand"] is None
    assert run["input_provenance"]["rural_demand"] == "MISSING"
    assert not _project(run, "A02")["eligible"]
    assert _project(run, "A02")["eligibility_status"] == "NEEDS_VERIFICATION"
    assert "rural_primary: demand is missing" in run["missing_evidence"]
    assert run["result"]["verified"]


def test_missing_asset_inventory_blocks_reuse_claim():
    tables = demo_registry()
    tables["assets"] = []
    snapshot = validate_registry(tables)
    run = run_registry_plan(snapshot, _all_ids(snapshot))
    assert run["inputs"]["stock"] is None
    assert run["input_provenance"]["reader_stock"] == "MISSING"
    assert not _project(run, "A11")["eligible"]
    assert run["result"]["verified"]


def test_unvalidated_or_live_reference_scope_cannot_be_solved():
    snapshot = _snapshot()
    invalid = dict(snapshot, status="INVALID")
    try:
        run_registry_plan(invalid, _all_ids(snapshot))
    except ValueError as error:
        assert "Validate" in str(error)
    else:
        raise AssertionError("Invalid snapshot was accepted")
    observed = dict(snapshot, data_status="LIVE")
    try:
        run_registry_plan(observed, _all_ids(snapshot))
    except ValueError as error:
        assert "LIVE" in str(error)
    else:
        raise AssertionError("Simulated catalogue was used for a live scope")
