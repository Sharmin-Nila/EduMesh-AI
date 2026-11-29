"""Fictional V4 reference case recomputed from local needs on each scenario run."""

from copy import deepcopy
from decimal import Decimal
from fractions import Fraction

from edumesh.eligibility import evaluate_candidate
from edumesh.reuse import cost_resource_bundle
from edumesh.scoring import score_project


CRORE = 10_000_000
BASE = {
    "rural_demand": 1000, "rural_seats": 700,
    "urban_demand": 800, "urban_seats": 1000,
    "safety_defect": True, "primary_proficiency": 40,
    "secondary_lab_repair": True, "secondary_practical": (8, 20),
    "retention_pct": 68, "college_lab_access_gap": True,
    "college_practical": (10, 20),
    "research_spend": 2, "university_spend": 40,
    "research_ready": True, "industry_partner_ready": True,
    "industry_joint": (1, 10), "sustainability_gap": True,
    "tvet_practical": (12, 24), "stock": 250,
}
PAYROLL_CRORE = {
    "rural_primary": 8, "urban_primary": 7, "secondary": 14,
    "college": 9, "tvet": 5, "higher": 12,
}
FLOORS_CRORE = {"primary": 3, "secondary": 4, "college": 2, "tvet": 2, "higher": 4}
CAPS_CRORE = {"higher": 8}

NAMES = {
    "A01": "Safety repair", "A02": "Rural expansion", "A03": "Primary teacher support",
    "A04": "Secondary lab repair", "A05": "Secondary practical education",
    "A06": "Secondary retention", "A07": "College shared lab",
    "A08": "College practical education", "A09": "University research grants",
    "A10": "Industry research pilot", "A11": "Reusable SDG 12 learning pack",
    "A12": "Urban expansion", "A13": "TVET practical education",
    "A14": "Secondary lab replacement",
}


def shortfall(actual, target):
    actual, target = Fraction(actual), Fraction(target)
    if target <= 0 or actual < 0:
        raise ValueError("Invalid local need numerator or target")
    return min(Fraction(1), max(Fraction(0), (target - actual) / target))


def _cost(crore, *, allow_zero=False):
    value = Decimal(str(crore)) * CRORE
    if value != value.to_integral_value() or value < (0 if allow_zero else 1):
        raise ValueError("Amount must convert to whole nonnegative BDT")
    return int(value)


def candidate_set(inputs):
    """Compute need subscores and eligibility from fictional local inputs."""
    data = deepcopy(inputs)
    rows = []

    def add(pid, level, category, crore, severity, other, reason,
            *, ready=True, asset_units=None):
        cost = _cost(crore)
        score = score_project(
            severity,
            dict(zip(("equity", "resource", "readiness", "evidence"), other, strict=True)),
            evidence_ids=[f"DEMO-NEED-{pid}", "DEMO-RUBRIC-V1"],
        )
        eligibility = evaluate_candidate(
            need_severity=severity, cost_bdt=cost, authority=True,
            verified_need=True, evidence_id=f"DEMO-NEED-{pid}", ready=ready,
        )
        rows.append({
            "id": pid, "name": NAMES[pid], "level": level, "category": category,
            "cost": cost, "need": score["components"]["need"],
            "components": list(score["components"].values()),
            "points": score["points"], "eligible": eligibility["status"] == "ELIGIBLE",
            "eligibility_status": eligibility["status"], "reason": reason,
            "evidence_ids": score["evidence_ids"],
            "asset_units": asset_units or {}, "data_status": "SIMULATED",
        })

    rgap = (shortfall(data["rural_seats"], data["rural_demand"])
            if data["rural_seats"] is not None and data["rural_demand"] is not None else None)
    ugap = (shortfall(data["urban_seats"], data["urban_demand"])
            if data["urban_seats"] is not None and data["urban_demand"] is not None else None)
    add("A01", "primary", "safety", 3, int(data["safety_defect"] or False),
        (6, 5, 5, 4), "inspected safety defect")
    add("A02", "primary", "construction", 4,
        min(Fraction(1), rgap / Fraction(3, 10)) if rgap is not None else 0,
        (6, 1, 4, 3), "verified rural seat gap; feasible alternatives checked")
    add("A03", "primary", "teacher_support", 3, shortfall(data["primary_proficiency"], 70),
        (5, 5, 4, 3), "foundational proficiency gap")
    add("A04", "secondary", "repair", 2, int(data["secondary_lab_repair"] or False),
        (5, 5, 4, 3), "inspected repairable lab")
    add("A05", "secondary", "practical", 4,
        shortfall(Fraction(*data["secondary_practical"]), Fraction(4, 5)),
        (5, 5, 4, 3), "practical delivery below the illustrative 80% target")
    add("A06", "secondary", "retention", 3, shortfall(data["retention_pct"], 90),
        (6, 3, 4, 3), "cohort retention below local target")
    add("A07", "college", "shared_lab", 2, int(data["college_lab_access_gap"]),
        (4, 5, 4, 3), "verified unmet lab access")
    add("A08", "college", "practical", 2,
        shortfall(Fraction(*data["college_practical"]), Fraction(4, 5)),
        (4, 5, 4, 3), "practical delivery gap")
    add("A09", "higher", "research", 4,
        shortfall(Fraction(data["research_spend"], data["university_spend"]), Fraction(8, 100))
        if data["research_spend"] is not None and data["university_spend"] else 0,
        (3, 4, 5, 4), "reviewed research opportunity and fictional funding target",
        ready=data["research_ready"])
    add("A10", "higher", "industry", 2,
        shortfall(Fraction(*data["industry_joint"]), Fraction(3, 10)),
        (3, 4, 5, 4), "verified partner and joint-project gap",
        ready=data["industry_partner_ready"])
    bundle = cost_resource_bundle(
        demand=400, transferable=data["stock"] or 0, transfer_cost_bdt=200,
        new_cost_bdt=1000, other_cost_bdt=9_600_000,
    )
    add("A11", "secondary", "sdg12", Decimal(bundle["total_project_cost_bdt"]) / CRORE,
        int(data["sustainability_gap"]),
        (4, min(5, -(-5 * bundle["transferred"] // 250)), 4, 3),
        "teacher-reviewed sustainability pack and compatible surplus",
        asset_units={"readers": bundle["transferred"]})
    add("A12", "primary", "construction", 8,
        min(Fraction(1), ugap / Fraction(3, 10)) if ugap is not None else 0,
        (5, 1, 4, 3), "verified urban seat gap; feasible alternatives checked")
    add("A13", "tvet", "practical", 2,
        shortfall(Fraction(*data["tvet_practical"]), Fraction(4, 5)),
        (5, 5, 4, 3), "TVET practical delivery gap")
    add("A14", "secondary", "replacement", 6, int(data["secondary_lab_repair"] or False),
        (5, 0, 4, 3), "alternative certified lab restoration; conflicts with repair")
    return rows, bundle


def demo_problem(inputs=None, *, total_crore=100, floors=None, caps=None,
                 project_overrides=None, protected_crore=10, commitments_crore=0,
                 reserve_crore=5, salary_crore=None):
    data = deepcopy(BASE if inputs is None else inputs)
    rows, bundle = candidate_set(data)
    for row in rows:
        override = (project_overrides or {}).get(row["id"], {})
        if override:
            if "cost" in override:
                row["cost"] = override["cost"]
            if "points" in override:
                row["points"] = override["points"]
    budget = {
        "total": _cost(total_crore, allow_zero=True),
        "salary": (sum(PAYROLL_CRORE.values()) * CRORE if salary_crore is None
                   else _cost(salary_crore, allow_zero=True)),
        "protected": _cost(protected_crore, allow_zero=True),
        "commitments": _cost(commitments_crore, allow_zero=True),
        "reserve": _cost(reserve_crore, allow_zero=True),
    }
    floor_values = FLOORS_CRORE if floors is None else floors
    cap_values = CAPS_CRORE if caps is None else caps
    problem = {
        "mode": "SIMULATED", "scope_id": "DEMO-REGIONAL-PORTFOLIO",
        "fiscal_year": "2026-27", "currency": "BDT",
        "budget": budget, "projects": rows,
        "floors": {level: _cost(amount, allow_zero=True) for level, amount in floor_values.items()},
        "caps": {level: _cost(amount, allow_zero=True) for level, amount in cap_values.items()},
        "required": ["A01"] if data["safety_defect"] else [],
        "any_of": [["A05", ["A04", "A14"]], ["A08", ["A07"]], ["A10", ["A09"]]],
        "conflicts": [["A04", "A14"]],
        "stock_cap": {"readers": data["stock"] or 0},
        "funds": {"UNRESTRICTED": max(0, budget["total"] - budget["salary"]
                  - budget["protected"] - budget["commitments"] - budget["reserve"])}
    }
    return problem, bundle
