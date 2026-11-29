"""The public budget story must reconcile to the actual solver result."""

import pytest

from app.plan_presentation import budget_distribution, category_distribution, level_distribution
from app.local_services import LocalServices
from edumesh.demo import BASE, CAPS_CRORE, FLOORS_CRORE
from edumesh.scenarios import run_scenario


def test_reference_budget_displays_every_deduction_and_balance():
    run = run_scenario()
    lines = budget_distribution(run)
    assert [(row["Item"], row["BDT"]) for row in lines] == [
        ("Protected salary", 550_000_000),
        ("Other protected costs", 100_000_000),
        ("Existing commitments", 0),
        ("Reserve", 50_000_000),
        ("Selected projects", 289_800_000),
        ("Unallocated balance", 10_200_000),
    ]
    assert sum(row["BDT"] for row in lines) == run["problem"]["budget"]["total"]
    assert sum(row["Crore BDT"] for row in level_distribution(run)) == 28.98
    assert sum(row["Crore BDT"] for row in category_distribution(run)) == 28.98


def test_changed_salary_is_protected_and_reconciled():
    run = run_scenario(salary_crore=60)
    assert run["result"]["verified"]
    lines = budget_distribution(run)
    assert lines[0]["Crore BDT"] == 60
    assert sum(row["BDT"] for row in lines) == 1_000_000_000
    assert run["result"]["spent"] == 249_800_000


def test_no_feasible_plan_cannot_be_displayed_as_distribution():
    run = run_scenario(total_crore=60)
    with pytest.raises(ValueError):
        budget_distribution(run)


def test_edited_project_cost_reaches_solver_and_budget_display():
    service = LocalServices({})
    run = service.solve_plan(
        local_inputs=BASE, total_crore=100, salary_crore=55,
        protected_crore=10, commitments_crore=0, reserve_crore=5,
        floors=FLOORS_CRORE, caps=CAPS_CRORE,
        project_overrides={"A02": {"cost": 80_000_000}},
    )
    assert run["result"]["verified"]
    assert next(row["cost"] for row in run["problem"]["projects"] if row["id"] == "A02") == 80_000_000
    assert sum(row["BDT"] for row in budget_distribution(run)) == 1_000_000_000
