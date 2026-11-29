"""Salary-protected CP-SAT portfolio solver and independent verifier."""

import hashlib
import json

from ortools.sat.python import cp_model


LEVELS = ("primary", "secondary", "college", "tvet", "higher")
VALID_SOLUTIONS = {"OPTIMAL", "FEASIBLE"}
BUDGET_KEYS = ("total", "salary", "protected", "commitments", "reserve")


def _money(value, label, *, positive=False):
    if type(value) is not int or value < (1 if positive else 0):
        raise ValueError(f"{label} must be a {'positive' if positive else 'nonnegative'} integer BDT amount")


def flexible_budget(budget):
    for key in BUDGET_KEYS:
        _money(budget.get(key), key)
    return budget["total"] - sum(budget[key] for key in BUDGET_KEYS[1:])


def _validate(problem, force, exclude):
    budget = problem["budget"]
    flexible = flexible_budget(budget)
    rows = problem.get("projects")
    if not isinstance(rows, list) or not rows:
        raise ValueError("A reviewed project catalogue is required")
    ids = [row.get("id") for row in rows]
    if any(not isinstance(pid, str) or not pid for pid in ids) or len(ids) != len(set(ids)):
        raise ValueError("Project IDs must be unique nonempty strings")
    for row in rows:
        pid = row["id"]
        if row.get("level") not in LEVELS:
            raise ValueError(f"{pid}: invalid education level")
        _money(row.get("cost"), f"{pid} cost", positive=True)
        points = row.get("points")
        if type(points) is not int or not 0 <= points <= 30:
            raise ValueError(f"{pid}: points must be an integer from 0 to 30")
        if type(row.get("eligible")) is not bool:
            raise ValueError(f"{pid}: eligibility must be a Boolean")
        for field in ("service_units", "asset_units"):
            for key, quantity in row.get(field, {}).items():
                if not isinstance(key, str) or not key or type(quantity) is not int or quantity < 0:
                    raise ValueError(f"{pid}: invalid {field}")
    floors = problem.get("floors", {})
    caps = problem.get("caps", {})
    for name, envelope in (("floor", floors), ("cap", caps)):
        for level, amount in envelope.items():
            if level not in LEVELS:
                raise ValueError(f"Unknown {name} education level: {level}")
            _money(amount, f"{name} for {level}")
    if any(floors.get(level, 0) > cap for level, cap in caps.items()):
        raise ValueError("A level floor exceeds its cap")
    required = set(problem.get("required", ())) | set(force)
    excluded = set(exclude)
    if required & excluded:
        raise ValueError("A project cannot be forced and excluded together")
    any_of = problem.get("any_of", ())
    conflicts = problem.get("conflicts", ())
    refs = required | excluded
    for child, parents in any_of:
        if not parents or child in parents:
            raise ValueError("Invalid prerequisite group")
        refs.update((child, *parents))
    for a, b in conflicts:
        if a == b:
            raise ValueError("A project cannot conflict with itself")
        refs.update((a, b))
    if refs - set(ids):
        raise ValueError(f"Unknown project references: {sorted(refs - set(ids))}")
    if any(not next(row for row in rows if row["id"] == pid)["eligible"] for pid in required):
        return flexible, "REQUIRED_INELIGIBLE"
    funds = problem.get("funds", {})
    for fund, amount in funds.items():
        if not isinstance(fund, str) or not fund:
            raise ValueError("Invalid fund ID")
        _money(amount, f"fund {fund}")
    if funds:
        for row in rows:
            allowed = row.get("allowed_funds", tuple(funds))
            if not isinstance(allowed, (list, tuple)) or not allowed or set(allowed) - set(funds):
                raise ValueError(f"{row['id']}: invalid allowed funds")
    for name in ("coverage_min", "stock_cap"):
        for key, value in problem.get(name, {}).items():
            if not isinstance(key, str) or not key or type(value) is not int or value < 0:
                raise ValueError(f"Invalid {name} rule")
    if max(budget["total"], sum(row["cost"] for row in rows)) >= 2**60:
        raise ValueError("Solver coefficient bound exceeded")
    return flexible, None


def verify_solution(problem, result, *, force=(), exclude=()):
    """Recompute every modeled hard constraint without reading solver variables."""
    selected = result.get("selected")
    if selected is None:
        return ["NO_PORTFOLIO"]
    rows = {row["id"]: row for row in problem["projects"]}
    chosen = set(selected)
    errors = []
    if len(selected) != len(chosen) or chosen - rows.keys():
        errors.append("INVALID_SELECTION")
        return errors
    flexible = flexible_budget(problem["budget"])
    spent = sum(rows[pid]["cost"] for pid in chosen)
    by_level = {
        level: sum(rows[pid]["cost"] for pid in chosen if rows[pid]["level"] == level)
        for level in LEVELS
    }
    points = sum(rows[pid]["points"] for pid in chosen)
    if spent > flexible or spent < 0:
        errors.append("BUDGET")
    if any(by_level[level] < amount for level, amount in problem.get("floors", {}).items()):
        errors.append("LEVEL_FLOOR")
    if any(by_level[level] > amount for level, amount in problem.get("caps", {}).items()):
        errors.append("LEVEL_CAP")
    if not (set(problem.get("required", ())) | set(force)) <= chosen or chosen & set(exclude):
        errors.append("REQUIRED_OR_EXCLUDED")
    if any(not rows[pid]["eligible"] for pid in chosen):
        errors.append("ELIGIBILITY")
    if any(child in chosen and not chosen.intersection(parents)
           for child, parents in problem.get("any_of", ())):
        errors.append("PREREQUISITE")
    if any(a in chosen and b in chosen for a, b in problem.get("conflicts", ())):
        errors.append("CONFLICT")
    for group, minimum in problem.get("coverage_min", {}).items():
        if sum(rows[pid].get("service_units", {}).get(group, 0) for pid in chosen) < minimum:
            errors.append(f"COVERAGE:{group}")
    for asset, capacity in problem.get("stock_cap", {}).items():
        if sum(rows[pid].get("asset_units", {}).get(asset, 0) for pid in chosen) > capacity:
            errors.append(f"STOCK:{asset}")
    funds = problem.get("funds", {})
    if funds:
        allocations = result.get("fund_allocations", {})
        by_fund = {fund: 0 for fund in funds}
        for pid in chosen:
            assigned = allocations.get(pid, {})
            allowed = set(rows[pid].get("allowed_funds", tuple(funds)))
            if sum(assigned.values()) != rows[pid]["cost"] or set(assigned) - allowed:
                errors.append(f"FUND_ASSIGNMENT:{pid}")
            for fund, amount in assigned.items():
                if fund not in funds or type(amount) is not int or amount < 0:
                    errors.append(f"FUND_VALUE:{pid}")
                else:
                    by_fund[fund] += amount
        if any(by_fund[fund] > limit for fund, limit in funds.items()):
            errors.append("FUND_CAP")
    if result.get("spent") != spent or result.get("points") != points:
        errors.append("RESULT_TOTAL")
    if result.get("by_level") != by_level or result.get("unallocated") != flexible - spent:
        errors.append("RESULT_BREAKDOWN")
    budget = problem["budget"]
    if sum(budget[key] for key in BUDGET_KEYS[1:]) + spent + (flexible - spent) != budget["total"]:
        errors.append("ACCOUNTING")
    return sorted(set(errors))


def solve_portfolio(problem, *, force=(), exclude=(), timeout=15):
    if not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ValueError("Solver timeout must be positive")
    flexible, precheck = _validate(problem, force, exclude)
    budget = problem["budget"]
    fingerprint = hashlib.sha256(json.dumps(problem, sort_keys=True).encode()).hexdigest()
    base = {"salary": budget["salary"], "flexible": flexible, "input_hash": fingerprint}
    if flexible < 0:
        return {**base, "status": "PROTECTED_BUDGET_SHORTFALL", "selected": None,
                "shortfall": -flexible, "verified": False}
    if precheck or sum(problem.get("floors", {}).values()) > flexible:
        return {**base, "status": "INFEASIBLE", "selected": None,
                "reason": precheck or "LEVEL_MINIMA", "verified": False}
    rows = problem["projects"]
    model = cp_model.CpModel()
    x = {row["id"]: model.NewBoolVar(row["id"]) for row in rows}
    spend = sum(row["cost"] * x[row["id"]] for row in rows)
    points = sum(row["points"] * x[row["id"]] for row in rows)
    model.Add(spend <= flexible)
    for level, floor in problem.get("floors", {}).items():
        model.Add(sum(row["cost"] * x[row["id"]] for row in rows if row["level"] == level) >= floor)
    for level, cap in problem.get("caps", {}).items():
        model.Add(sum(row["cost"] * x[row["id"]] for row in rows if row["level"] == level) <= cap)
    for row in rows:
        if not row["eligible"]:
            model.Add(x[row["id"]] == 0)
    for pid in set(problem.get("required", ())) | set(force):
        model.Add(x[pid] == 1)
    for pid in exclude:
        model.Add(x[pid] == 0)
    for child, parents in problem.get("any_of", ()):
        model.Add(x[child] <= sum(x[pid] for pid in parents))
    for a, b in problem.get("conflicts", ()):
        model.Add(x[a] + x[b] <= 1)
    for group, minimum in problem.get("coverage_min", {}).items():
        model.Add(sum(row.get("service_units", {}).get(group, 0) * x[row["id"]]
                      for row in rows) >= minimum)
    for asset, capacity in problem.get("stock_cap", {}).items():
        model.Add(sum(row.get("asset_units", {}).get(asset, 0) * x[row["id"]]
                      for row in rows) <= capacity)
    funds = problem.get("funds", {})
    allocations = {}
    if funds:
        for row in rows:
            pid = row["id"]
            allocations[pid] = {}
            for fund in row.get("allowed_funds", tuple(funds)):
                allocations[pid][fund] = model.NewIntVar(0, row["cost"], f"fund_{pid}_{fund}")
            model.Add(sum(allocations[pid].values()) == row["cost"] * x[pid])
        for fund, limit in funds.items():
            model.Add(sum(allocations[pid].get(fund, 0) for pid in allocations) <= limit)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = timeout
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 42
    model.Maximize(points)
    first_code = solver.Solve(model)
    status = solver.StatusName(first_code)
    if status not in VALID_SOLUTIONS:
        return {**base, "status": status, "selected": None, "verified": False}
    chosen = [row["id"] for row in rows if solver.Value(x[row["id"]])]
    optimum_points = sum(row["points"] for row in rows if row["id"] in chosen)
    bound = float(solver.BestObjectiveBound())
    tie_status = "NOT_RUN"
    first_allocations = {
        pid: {fund: int(solver.Value(var)) for fund, var in allocations[pid].items()
              if solver.Value(var) > 0} for pid in chosen
    } if funds else {}
    if status == "OPTIMAL":
        model.Add(points == optimum_points)
        model.Minimize(spend)
        second_code = solver.Solve(model)
        tie_status = solver.StatusName(second_code)
        if tie_status in VALID_SOLUTIONS:
            chosen = [row["id"] for row in rows if solver.Value(x[row["id"]])]
    chosen_set = set(chosen)
    by_level = {
        level: sum(row["cost"] for row in rows if row["id"] in chosen_set and row["level"] == level)
        for level in LEVELS
    }
    used = sum(by_level.values())
    fund_allocations = {}
    if funds and tie_status in VALID_SOLUTIONS:
        fund_allocations = {
            pid: {fund: int(solver.Value(var)) for fund, var in allocations[pid].items()
                  if solver.Value(var) > 0}
            for pid in chosen
        }
    elif funds:
        fund_allocations = first_allocations
    result = {
        **base, "status": status, "cost_tie_break_status": tie_status,
        "primary_objective_bound": bound, "selected": chosen,
        "points": sum(row["points"] for row in rows if row["id"] in chosen_set),
        "spent": used, "unallocated": flexible - used,
        "by_level": by_level, "fund_allocations": fund_allocations,
        "solver": "OR-Tools CP-SAT", "solver_seed": 42,
    }
    result["violations"] = verify_solution(problem, result, force=force, exclude=exclude)
    result["verified"] = not result["violations"]
    return result
