"""Bind a validated institution snapshot to one simulated portfolio solve."""

from collections import defaultdict
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction

from edumesh.demo import BASE, CAPS_CRORE, CRORE, FLOORS_CRORE, demo_problem
from edumesh.optimizer import solve_portfolio
from edumesh.scoring import score_project
from edumesh.eligibility import evaluate_candidate


PROJECT_ROLES = {
    "A01": ("rural_primary",), "A02": ("rural_primary",),
    "A03": ("rural_primary", "urban_primary"),
    "A04": ("secondary",), "A05": ("secondary",), "A06": ("secondary",),
    "A07": ("college",), "A08": ("college",),
    "A09": ("higher",), "A10": ("higher",), "A11": ("secondary",),
    "A12": ("urban_primary",), "A13": ("tvet",), "A14": ("secondary",),
}


def _block(row, reason):
    row["eligible"] = False
    row["eligibility_status"] = "NEEDS_VERIFICATION"
    row["score_status"] = "UNKNOWN"
    row["points"] = 0
    row["components"] = [0, 0, 0, 0, 0]
    row["reason"] = reason


def run_registry_plan(snapshot, selected_ids, *, total_crore=100,
                      protected_crore=10, commitments_crore=0, reserve_crore=5,
                      supplemental_inputs=None, floors=None, caps=None,
                      project_overrides=None, force_replacement=False,
                      custom_projects=None):
    """Use selected registry rows as salary, capacity, facility, research and stock inputs.

    Supplemental learning and policy values remain labelled as synthetic scenario
    assumptions. A production project catalogue is not inferred from this demo.
    """
    if snapshot.get("status") != "VALID" or not snapshot.get("snapshot_id"):
        raise ValueError("Validate the institution registry before planning")
    if snapshot.get("data_status") != "SIMULATED":
        raise ValueError("The reference projects are simulated; LIVE planning needs reviewed project evidence")
    institutions = {row["institution_id"]: row for row in snapshot["records"]["institutions"]}
    chosen = set(selected_ids)
    if not chosen or len(selected_ids) != len(chosen) or chosen - institutions.keys():
        raise ValueError("Select at least one known institution without duplicates")
    selected = [institutions[pid] for pid in sorted(chosen)]
    periods = {row["fiscal_year"] for row in selected}
    countries = {row["country_code"] for row in selected}
    currencies = {row["currency"] for row in selected}
    if len(periods) != 1 or len(countries) != 1 or len(currencies) != 1:
        raise ValueError("Selected institutions must share one country, fiscal year, and currency")
    roles = defaultdict(list)
    for row in selected:
        if row.get("planning_role"):
            roles[row["planning_role"]].append(row)
    facilities = [row for row in snapshot["records"]["facilities"] if row["institution_id"] in chosen]
    assets = [row for row in snapshot["records"].get("assets", []) if row["institution_id"] in chosen]
    research = [row for row in snapshot["records"]["research"] if row["institution_id"] in chosen]
    supplemental = deepcopy(supplemental_inputs or {})
    allowed = set(BASE) - {
        "rural_demand", "rural_seats", "urban_demand", "urban_seats",
        "safety_defect", "secondary_lab_repair", "stock", "research_spend", "university_spend",
    }
    if set(supplemental) - allowed:
        raise ValueError("Registry-derived inputs cannot be overridden in this plan")
    inputs = {**deepcopy(BASE), **supplemental}
    missing = set()
    for field in ("rural_demand", "rural_seats", "urban_demand", "urban_seats",
                  "safety_defect", "secondary_lab_repair", "stock",
                  "research_spend", "university_spend"):
        inputs[field] = None

    def capacity(role, prefix):
        records = roles.get(role, [])
        if not records:
            missing.add(f"{role}: no selected institution")
            return
        inputs[f"{prefix}_seats"] = sum(row["capacity"] for row in records)
        demands = [row["school_age_demand"] for row in records]
        if any(value is None for value in demands) or sum(demands) <= 0:
            missing.add(f"{role}: demand is missing")
        else:
            inputs[f"{prefix}_demand"] = sum(demands)

    capacity("rural_primary", "rural")
    capacity("urban_primary", "urban")
    rural_ids = {row["institution_id"] for row in roles.get("rural_primary", [])}
    secondary_ids = {row["institution_id"] for row in roles.get("secondary", [])}
    rural_facilities = [row for row in facilities if row["institution_id"] in rural_ids]
    if not rural_facilities and rural_ids:
        missing.add("rural_primary: safety inspection is missing")
    if rural_facilities:
        inputs["safety_defect"] = any(
            row["safety_status"].lower() in ("inspected_unsafe", "unsafe", "defect")
            for row in rural_facilities
        )
    secondary_labs = [row for row in facilities if row["institution_id"] in secondary_ids
                      and "lab" in row["facility_type"].lower()]
    if not secondary_labs and secondary_ids:
        missing.add("secondary: lab inspection is missing")
    if secondary_labs:
        inputs["secondary_lab_repair"] = any(
            row["repair_cost_bdt"] > 0 and row["remaining_life_years"] > 0
            for row in secondary_labs
        )
    reader_assets = [row for row in assets if row["institution_id"] in secondary_ids
                     and row["asset_type"] == "reader"]
    if not reader_assets and secondary_ids:
        missing.add("secondary: reader inventory is missing")
    if reader_assets:
        inputs["stock"] = sum(row["transferable_quantity"] for row in reader_assets
                              if row["safe"] and row["compatible"])
    higher_ids = {row["institution_id"] for row in roles.get("higher", [])}
    higher_research = [row for row in research if row["institution_id"] in higher_ids]
    if higher_ids and not higher_research:
        missing.add("higher: research spending record is missing")
    if higher_research:
        inputs["research_spend"] = sum(row["actual_research_spending"] for row in higher_research)
        inputs["university_spend"] = sum(row["total_expenditure"] for row in higher_research)
        if inputs["university_spend"] <= 0:
            missing.add("higher: total expenditure is zero")
            inputs["university_spend"] = None

    payroll_bdt = sum(row["locked_salary"] for row in selected)
    problem, bundle = demo_problem(
        inputs, total_crore=total_crore,
        salary_crore=Decimal(payroll_bdt) / CRORE,
        protected_crore=protected_crore, commitments_crore=commitments_crore,
        reserve_crore=reserve_crore,
        floors=FLOORS_CRORE if floors is None else floors,
        caps=CAPS_CRORE if caps is None else caps,
        project_overrides=project_overrides,
    )
    for proposal in custom_projects or ():
        pid = str(proposal.get("id", ""))
        institution_id = proposal.get("institution_id")
        if (not pid.startswith("USER-A") or pid in {row["id"] for row in problem["projects"]}
                or institution_id not in chosen):
            raise ValueError("Officer proposal needs a unique ID and a selected institution")
        name = str(proposal.get("name", "")).strip()
        source_id = str(proposal.get("source_id", "")).strip()
        cost = proposal.get("cost")
        need = proposal.get("need_percent")
        if not name or not source_id or type(cost) is not int or cost <= 0 or type(need) is not int or not 0 <= need <= 100:
            raise ValueError("Officer proposal needs a name, evidence note, positive BDT cost and need from 0 to 100")
        scores = {key: proposal.get(key) for key in ("equity", "resource", "readiness", "evidence")}
        score = score_project(Fraction(need, 100), scores,
                              evidence_ids=[source_id, snapshot["snapshot_id"]],
                              rule_version="officer-scenario-v1")
        eligibility = evaluate_candidate(
            need_severity=Fraction(need, 100), cost_bdt=cost, authority=True,
            verified_need=scores["evidence"] >= 2, evidence_id=source_id,
            ready=scores["readiness"] >= 3,
        )
        actual_cost = (project_overrides or {}).get(pid, {}).get("cost", cost)
        problem["projects"].append({
            "id": pid, "name": name, "level": institutions[institution_id]["education_level"],
            "category": str(proposal.get("category", "other")),
            "cost": actual_cost, "need": score["components"]["need"],
            "components": list(score["components"].values()), "points": score["points"],
            "eligible": eligibility["status"] == "ELIGIBLE",
            "eligibility_status": eligibility["status"],
            "reason": f"Officer-proposed option for {institutions[institution_id]['name']}; "
                      f"{eligibility['reason']}",
            "evidence_ids": score["evidence_ids"], "asset_units": {},
            "data_status": "USER_REPORTED", "institution_ids": [institution_id],
            "registry_snapshot_id": snapshot["snapshot_id"],
        })
    problem.update({
        "registry_snapshot_id": snapshot["snapshot_id"],
        "selected_institution_ids": sorted(chosen),
        "scope_id": "REGISTRY-" + snapshot["snapshot_id"],
        "fiscal_year": next(iter(periods)),
        "country_code": next(iter(countries)),
        "currency": next(iter(currencies)),
        "source_refs": sorted(set(snapshot["source_refs"] +
                                  [str(row["source_id"]) for row in (custom_projects or ())])),
        "salary_source": "sum of selected institution locked_salary lines",
    })
    for row in problem["projects"]:
        if row["id"] not in PROJECT_ROLES:
            continue
        linked = [institution["institution_id"]
                  for role in PROJECT_ROLES[row["id"]] for institution in roles.get(role, [])]
        row["institution_ids"] = sorted(set(linked))
        row["registry_snapshot_id"] = snapshot["snapshot_id"]
        row["evidence_ids"] = sorted(set(row["evidence_ids"] + [snapshot["snapshot_id"]]))
        if not linked:
            _block(row, "No selected institution has the required planning role")
        elif row["id"] == "A02" and any(item.startswith("rural_primary: demand") for item in missing):
            _block(row, "Rural demand must be verified before expansion")
        elif row["id"] == "A12" and any(item.startswith("urban_primary: demand") for item in missing):
            _block(row, "Urban demand must be verified before expansion")
        elif row["id"] == "A01" and "rural_primary: safety inspection is missing" in missing:
            _block(row, "Safety inspection is missing")
        elif row["id"] == "A02" and inputs["rural_demand"] is None:
            _block(row, "Rural demand must be verified before expansion")
        elif row["id"] == "A12" and inputs["urban_demand"] is None:
            _block(row, "Urban demand must be verified before expansion")
        elif row["id"] in ("A04", "A14") and "secondary: lab inspection is missing" in missing:
            _block(row, "Lab inspection is missing")
        elif row["id"] == "A11" and "secondary: reader inventory is missing" in missing:
            _block(row, "Reader inventory is missing")
        elif row["id"] in ("A09", "A10") and any(item.startswith("higher: research") or
                                                    item.startswith("higher: total") for item in missing):
            _block(row, "University research expenditure evidence is missing")
        elif row["id"] == "A02":
            row["reason"] = (f"{inputs['rural_demand']:,} eligible places and {inputs['rural_seats']:,} "
                             f"safe seats in selected rural schools")
        elif row["id"] == "A12":
            row["reason"] = (f"{inputs['urban_demand']:,} eligible places and {inputs['urban_seats']:,} "
                             f"safe seats in selected urban schools")
    force = ("A14",) if force_replacement else ()
    result = solve_portfolio(problem, force=force)
    return {
        "problem": problem, "resource_bundle": bundle, "result": result,
        "inputs": inputs, "force": list(force), "exclude": [],
        "custom_projects": list(custom_projects or ()),
        "scenario_origin": "USER_ENTERED" if any(row["data_status"] == "USER_REPORTED"
                                                 for row in selected) else "DEMO",
        "registry_snapshot_id": snapshot["snapshot_id"],
        "selected_institution_ids": sorted(chosen),
        "missing_evidence": sorted(missing),
        "input_provenance": {
            "salary": "REGISTRY",
            "rural_capacity": "REGISTRY" if inputs["rural_seats"] is not None else "MISSING",
            "rural_demand": "REGISTRY" if inputs["rural_demand"] is not None else "MISSING",
            "urban_capacity": "REGISTRY" if inputs["urban_seats"] is not None else "MISSING",
            "urban_demand": "REGISTRY" if inputs["urban_demand"] is not None else "MISSING",
            "safety": "REGISTRY" if inputs["safety_defect"] is not None else "MISSING",
            "lab_repair": "REGISTRY" if inputs["secondary_lab_repair"] is not None else "MISSING",
            "reader_stock": "REGISTRY" if inputs["stock"] is not None else "MISSING",
            "research_spending": "REGISTRY" if inputs["research_spend"] is not None else "MISSING",
            "other_needs": "SIMULATED_OFFICER_INPUT",
        },
    }
