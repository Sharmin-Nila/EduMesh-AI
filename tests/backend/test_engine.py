"""Reference outcomes and failure paths from the V4 integrated case."""

from copy import deepcopy

import pytest

from app.demo.registry import CASES
from edumesh.audit import record_review, verify_review_chain
from edumesh.data import data_inventory
from edumesh.demo import BASE
from edumesh.diagnose import country_profile, fit_lcg
from edumesh.explain import explain_project
from edumesh.forecast import backtest_forecast
from edumesh.institutions import validate_registry
from edumesh.metrics import institution_metrics, research_metrics
from edumesh.optimizer import solve_portfolio, verify_solution
from edumesh.reuse import cost_resource_bundle
from edumesh.scenarios import compare_scenarios, run_scenario


def test_historical_sources_and_model_reproduction():
    inventory = data_inventory()
    assert inventory["source_rows"] == {
        "basic_edu_share.csv": 468, "gender_edu_gap.csv": 9228,
        "learning_adjusted_years.csv": 637, "out_of_school_children.csv": 2580,
    }
    assert inventory["nonmissing_observations"] == 50015
    baseline, _ = fit_lcg()
    strict, _ = fit_lcg(True)
    assert (baseline["sample"], strict["sample"]) == (135, 55)
    assert baseline["r_squared"] == pytest.approx(0.81916831, abs=1e-7)
    assert strict["r_squared"] == pytest.approx(0.768, abs=0.002)
    assert country_profile("BGD")["flags"]["learning"] == "FLAGGED"
    forecast, _ = backtest_forecast()
    assert (forecast["train_rows"], forecast["validation_rows"],
            forecast["test_rows"], forecast["test_countries"]) == (836, 141, 264, 96)
    assert forecast["ridge_mae_pp"] < forecast["no_change_mae_pp"]


@pytest.mark.parametrize("options,points,spent", [
    ({}, 261, 289_800_000),
    ({"local_inputs": {**BASE, "rural_seats": 1050}}, 256, 279_800_000),
    ({"total_crore": 95}, 237, 249_800_000),
    ({"force": ("A14",)}, 234, 289_800_000),
    ({"local_inputs": {**BASE, "stock": 0}}, 256, 290_000_000),
])
def test_reference_portfolios(options, points, spent):
    run = run_scenario(**options)
    result = run["result"]
    assert (result["status"], result["points"], result["spent"], result["verified"]) == (
        "OPTIMAL", points, spent, True)
    assert verify_solution(run["problem"], result, force=options.get("force", ())) == []
    assert result["salary"] == 550_000_000


def test_shortfall_tamper_and_counterfactual():
    assert run_scenario(total_crore=60)["result"]["status"] == "PROTECTED_BUDGET_SHORTFALL"
    base = run_scenario()
    changed = run_scenario(local_inputs={**BASE, "rural_seats": 1050})
    assert compare_scenarios(base, changed)["removed"] == ["A02"]
    explanation = explain_project(base["problem"], base["result"], "A14")
    assert explanation["opportunity_cost_points"] == 27
    assert explain_project(base["problem"], base["result"], "A01")["status"] == "UNAVAILABLE"
    tampered = deepcopy(base["result"])
    tampered["selected"].append("A14")
    assert "CONFLICT" in verify_solution(base["problem"], tampered)


def test_stock_reuse_cost_counted_once_and_safety():
    bundle = cost_resource_bundle(demand=400, transferable=250,
                                  transfer_cost_bdt=200, new_cost_bdt=1000,
                                  other_cost_bdt=9_600_000)
    assert (bundle["transferred"], bundle["purchased"],
            bundle["material_cost_bdt"], bundle["total_project_cost_bdt"]) == (
                250, 150, 200_000, 9_800_000)
    with pytest.raises(ValueError):
        cost_resource_bundle(demand=400, transferable=250, transfer_cost_bdt=200,
                             new_cost_bdt=1000, safe=False)


def test_registry_snapshot_metrics_and_invalid_rows():
    a = validate_registry(CASES["A: rural school has 700 safe seats"][0])
    b = validate_registry(CASES["B: rural school has 1,050 safe seats"][0])
    assert a["status"] == b["status"] == "VALID"
    assert a["snapshot_id"] != b["snapshot_id"]
    assert a["capacity"][0]["shortage"] == 300
    assert b["capacity"][0]["shortage"] == 0
    metrics = {row["metric_id"]: row["value"] for row in institution_metrics(a)["metrics"]}
    assert metrics["IUR"] == 25
    assert metrics["AUR"] == 75
    assert metrics["LCE"] is None
    research = {row["metric_id"]: row["value"] for row in research_metrics(a)["metrics"]}
    assert research["RIR"] == 5
    assert research["RIE"] is None
    invalid = validate_registry(CASES["Errors: duplicate ID, invalid value, missing verifier"][0])
    assert invalid["status"] == "INVALID"
    assert invalid["snapshot_id"] is None


def test_review_log_binds_exact_verified_result_and_detects_tampering(tmp_path):
    run = run_scenario()
    db = tmp_path / "review.sqlite3"
    receipt = record_review(problem=run["problem"], result=run["result"], snapshot_id="SIMULATED-V4",
                            reviewer="Test reviewer", reason="Reference validation", db_path=db)
    assert receipt["input_hash"] == run["result"]["input_hash"]
    assert verify_review_chain(db)
    import sqlite3
    with sqlite3.connect(db) as connection:
        connection.execute("UPDATE reviews SET reason='tampered'")
    assert not verify_review_chain(db)
    with pytest.raises(ValueError):
        record_review(problem=run["problem"], result={**run["result"], "verified": False},
                      snapshot_id="SIMULATED-V4", reviewer="Someone", reason="No", db_path=db)
