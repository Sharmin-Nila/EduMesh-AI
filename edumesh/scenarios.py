"""Fresh, immutable scenario solves for the V4 reference planning scope."""

from copy import deepcopy

from edumesh.demo import BASE, CAPS_CRORE, FLOORS_CRORE, demo_problem
from edumesh.optimizer import solve_portfolio


def run_scenario(*, local_inputs=None, total_crore=100, floors=None, caps=None,
                 force=(), exclude=(), project_overrides=None, protected_crore=10,
                 commitments_crore=0, reserve_crore=5, salary_crore=None):
    inputs = deepcopy(BASE if local_inputs is None else local_inputs)
    if set(inputs) != set(BASE):
        raise ValueError("A complete local input snapshot is required")
    problem, bundle = demo_problem(
        inputs, total_crore=total_crore,
        floors=deepcopy(FLOORS_CRORE if floors is None else floors),
        caps=deepcopy(CAPS_CRORE if caps is None else caps),
        project_overrides=deepcopy(project_overrides),
        protected_crore=protected_crore, commitments_crore=commitments_crore,
        reserve_crore=reserve_crore, salary_crore=salary_crore,
    )
    result = solve_portfolio(problem, force=force, exclude=exclude)
    return {"problem": problem, "resource_bundle": bundle, "result": result,
            "inputs": inputs, "force": list(force), "exclude": list(exclude)}


def compare_scenarios(base, changed):
    a, b = base["result"], changed["result"]
    if a["selected"] is None or b["selected"] is None:
        return {"status": "UNAVAILABLE", "reason": "Both scenarios need a feasible verified portfolio."}
    before, after = set(a["selected"]), set(b["selected"])
    return {
        "status": "COMPARABLE" if a["verified"] and b["verified"] else "UNVERIFIED",
        "base_input_hash": a["input_hash"], "scenario_input_hash": b["input_hash"],
        "added": sorted(after - before), "removed": sorted(before - after),
        "points_delta": b["points"] - a["points"],
        "spend_delta_bdt": b["spent"] - a["spent"],
        "salary_delta_bdt": b["salary"] - a["salary"],
        "unallocated_delta_bdt": b["unallocated"] - a["unallocated"],
    }
