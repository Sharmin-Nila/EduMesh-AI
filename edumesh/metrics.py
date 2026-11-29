"""Registry metrics with explicit unknown values for absent denominators."""

from decimal import Decimal, InvalidOperation


def ratio(numerator, denominator, *, scale=100):
    if numerator is None or denominator is None:
        return None
    try:
        top, bottom = Decimal(str(numerator)), Decimal(str(denominator))
    except InvalidOperation:
        return None
    if not top.is_finite() or not bottom.is_finite() or top < 0 or bottom <= 0:
        return None
    return round(float(top / bottom * scale), 2)


def _metric(mid, name, value, unit, formula, inputs, *, group, limitation,
            threshold=None, period="2026-27", source_refs=()):
    return {"metric_id": mid, "name": name, "value": value, "unit": unit,
            "formula": formula, "inputs": inputs, "threshold": threshold,
            "data_status": "SIMULATED" if value is not None else "MISSING",
            "limitations": limitation, "group": group,
            "observation_period": period, "source_refs": list(source_refs)}


def institution_metrics(snapshot):
    if snapshot.get("status") != "VALID":
        raise ValueError("Validate the registry first")
    institutions = snapshot["records"]["institutions"]
    facilities = snapshot["records"]["facilities"]
    known_demand = [r for r in institutions if r["school_age_demand"] is not None]
    demand = sum(r["school_age_demand"] for r in known_demand) if known_demand else None
    seats = sum(r["capacity"] for r in known_demand) if known_demand else None
    learners = sum(r["enrolment"] for r in institutions)
    capacity = sum(r["capacity"] for r in institutions)
    teachers = sum((r["teacher_fte"] for r in institutions), Decimal(0))
    usable = [r for r in facilities if r["functional"] and r["safety_status"].lower() in
              ("inspected_safe", "certified_safe")]
    labs = [r for r in facilities if "lab" in r["facility_type"].lower()]
    safe_labs = [r for r in usable if "lab" in r["facility_type"].lower()]
    available = sum(r["available_hours"] for r in usable)
    used = sum(r["used_hours"] for r in usable)
    metrics = [
        _metric("SSC", "Safe seat coverage", ratio(seats, demand), "percent",
                "100 × verified safe seats / verified demand",
                {"safe_seats": seats, "verified_demand": demand}, group="infrastructure",
                limitation="Only records with demand are included; capacity requires safety confirmation.",
                threshold="Investigate below 100%"),
        _metric("SG", "Seat gap", max(0, demand - seats) if demand is not None else None,
                "seats", "max(0, verified demand − seats)",
                {"demand": demand, "safe_seats": seats}, group="infrastructure",
                limitation="Catchment and shift options need review."),
        _metric("EUI", "Enrolment capacity use", ratio(learners, capacity), "percent",
                "100 × enrolment / safe functional seats",
                {"enrolment": learners, "capacity": capacity}, group="capacity",
                limitation="Enrolment is not a count of daily attendance."),
        _metric("IUR", "Infrastructure utilization rate", ratio(used, available)
                if facilities else None, "percent",
                "100 × used hours / available hours",
                {"used_hours": used, "available_hours": available if facilities else None},
                group="capacity", limitation="Only inventoried facilities are counted."),
        _metric("FLS", "Functional lab share", ratio(len(safe_labs), len(labs))
                if labs else None, "percent", "100 × safe functional labs / inventoried labs",
                {"safe_functional": len(safe_labs), "total": len(labs) if labs else None},
                group="infrastructure", limitation="An absent inventory is UNKNOWN, not zero."),
        _metric("PTR", "Pupil to teacher ratio", ratio(learners, teachers, scale=1),
                "times", "enrolment / teacher FTE",
                {"enrolment": learners, "teacher_fte": float(teachers)}, group="workforce",
                limitation="Mixed education levels should be compared separately."),
        _metric("LCE", "Learning conversion efficiency", None, "percent",
                "100 × learning-adjusted years / expected years",
                {"learning_adjusted_years": None, "expected_years": None}, group="learning",
                limitation="Local learning years are absent from this registry."),
        _metric("PLR", "Practical lesson realization", None, "percent",
                "100 × delivered practical hours / scheduled hours",
                {"delivered": None, "scheduled": None}, group="practical",
                limitation="Lesson delivery data are absent."),
        _metric("LCL", "Learning conversion loss", None, "percent",
                "100 × (1 − learning-adjusted years / expected years)",
                {"expected": None, "adjusted": None}, group="loss",
                limitation="Not measured locally and never a monetary loss."),
        _metric("PCDR", "Practical class delivery rate", None, "percent",
                "100 × delivered practical hours / scheduled hours",
                {"scheduled": None, "delivered": None}, group="practical",
                limitation="Practical schedule and delivery are missing."),
        _metric("AUR", "Asset underutilization ratio",
                round(100 - ratio(used, available), 2) if facilities and available else None,
                "percent", "100 × (1 − used hours / available safe functional hours)",
                {"used_hours": used, "available_hours": available if facilities else None},
                group="loss", limitation="Idle time is not financial loss."),
        _metric("AER", "Avoidable expenditure ratio", None, "percent",
                "100 × (equal-service baseline cost − alternative cost) / baseline cost",
                {"baseline_cost": None, "alternative_cost": None}, group="loss",
                limitation="No reviewed equal-service procurement alternatives are in this registry."),
        _metric("SCC", "Seat capacity shortfall", max(0, demand - seats) if demand is not None else None,
                "seats", "max(0, demand − safe seats)",
                {"demand": demand, "safe_seats": seats}, group="loss",
                limitation="Separate from learning and practical delivery gaps."),
    ]
    charts = {}
    if known_demand:
        first = known_demand[0]
        charts["seats"] = {"demand": first["school_age_demand"],
                           "safe_seats": first["capacity"], "scope": first["institution_id"]}
    if facilities and available:
        charts["capacity_use"] = {"used_pct": ratio(used, available),
                                  "unused_pct": round(100 - ratio(used, available), 2),
                                  "scope": ", ".join(r["facility_id"] for r in facilities)}
    return {"status": "OK", "data_mode": snapshot["data_mode"],
            "data_status": snapshot["data_status"],
            "source_refs": snapshot["source_refs"],
            "observation_period": snapshot["observation_period"],
            "snapshot_id": snapshot["snapshot_id"],
            "warnings": snapshot["warnings"], "metrics": metrics, "charts": charts}


def research_metrics(snapshot):
    if snapshot.get("status") != "VALID":
        raise ValueError("Validate the registry first")
    rows = snapshot["records"]["research"]
    if not rows:
        return {"status": "OK", "data_mode": snapshot["data_mode"],
                "data_status": snapshot["data_status"], "source_refs": [],
                "observation_period": snapshot["observation_period"],
                "snapshot_id": snapshot["snapshot_id"], "scope": "Higher education",
                "warnings": ["No research records supplied."], "metrics": [], "charts": []}
    total = lambda field: sum(r[field] for r in rows)
    research = total("actual_research_spending")
    budget = total("research_budget")
    expenditure = total("total_expenditure")
    industry = total("industry_funded_rd")
    metrics = [
        _metric("RIR", "Research investment ratio", ratio(research, expenditure),
                "percent", "100 × actual research spending / total expenditure",
                {"research_bdt": research, "total_bdt": expenditure}, group="funding",
                limitation="Spending alone does not show research quality."),
        _metric("RER", "Research execution ratio", ratio(research, budget),
                "percent", "100 × actual research spending / approved research budget",
                {"actual_bdt": research, "approved_bdt": budget}, group="funding",
                limitation="Check delays and readiness before changing allocations."),
        _metric("IFS", "Industry funding share", ratio(industry, research),
                "percent", "100 × industry-funded R&D / actual research spending",
                {"industry_bdt": industry, "research_bdt": research}, group="industry",
                limitation="Validate whether the numerator is received spending or commitment."),
        _metric("RIE", "Research output per real crore", None, "per_crore",
                "verified outputs / lagged inflation-adjusted research crore",
                {"verified_outputs": None, "lagged_real_spending": None}, group="outputs",
                limitation="Output dates, field mix and deflator are unavailable."),
        _metric("UICR", "Industry collaboration ratio", None, "percent",
                "100 × verified joint projects / all projects",
                {"joint_projects": None, "all_projects": total("projects_completed")},
                group="industry", limitation="Industry funding does not establish joint projects."),
        _metric("GEP", "Graduate employment", None, "percent",
                "100 × employed traced graduates / traced graduates",
                {"employed": None, "traced": None}, group="employment",
                limitation="A graduate tracer survey is required."),
    ]
    return {"status": "OK", "data_mode": snapshot["data_mode"],
            "data_status": snapshot["data_status"],
            "source_refs": [r["source_id"] for r in rows],
            "observation_period": snapshot["observation_period"],
            "snapshot_id": snapshot["snapshot_id"], "scope": "Higher education records",
            "warnings": snapshot["warnings"], "metrics": metrics, "charts": []}
