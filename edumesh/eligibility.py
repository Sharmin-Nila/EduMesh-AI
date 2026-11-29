"""Three-state operational eligibility based on local evidence."""


def evaluate_candidate(*, need_severity, cost_bdt, authority, verified_need,
                       evidence_id, safe=True, ready=True, mode="SIMULATED"):
    if mode not in ("SIMULATED", "LIVE"):
        raise ValueError("Invalid data mode")
    if type(cost_bdt) is not int or cost_bdt <= 0:
        return {"status": "NEEDS_VERIFICATION", "reason": "A positive reviewed BDT cost is required."}
    if not authority:
        return {"status": "INELIGIBLE", "reason": "This project is outside the authorized planning scope."}
    if safe is False:
        return {"status": "INELIGIBLE", "reason": "Required safety conditions are not met."}
    if need_severity is None or verified_need is None or ready is None:
        return {"status": "NEEDS_VERIFICATION", "reason": "Mandatory local need or readiness evidence is missing."}
    if need_severity <= 0:
        return {"status": "INELIGIBLE", "reason": "No verified need for this option under the current inputs."}
    if verified_need is False or ready is False:
        return {"status": "NEEDS_VERIFICATION", "reason": "Local need or implementation readiness needs review."}
    if mode == "LIVE" and not evidence_id:
        return {"status": "NEEDS_VERIFICATION", "reason": "A traceable reviewed evidence record is required."}
    return {"status": "ELIGIBLE", "reason": "Required local need, cost, scope and readiness are present."}
