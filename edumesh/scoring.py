"""Transparent 30-point preference rubric, separate from eligibility."""

from fractions import Fraction
from math import ceil


LIMITS = {"need": 10, "equity": 6, "resource": 5, "readiness": 5, "evidence": 4}


def score_project(severity, reviewed, *, evidence_ids=(), rule_version="demo-v1"):
    severity = Fraction(severity)
    if not 0 <= severity <= 1:
        raise ValueError("Need severity must be in [0, 1]")
    components = {"need": ceil(10 * severity)}
    for name in ("equity", "resource", "readiness", "evidence"):
        value = reviewed.get(name)
        if type(value) is not int or not 0 <= value <= LIMITS[name]:
            raise ValueError(f"Invalid or missing reviewed {name} score")
        components[name] = value
    if not rule_version or not isinstance(rule_version, str):
        raise ValueError("Scoring rule version is required")
    return {
        "components": components,
        "points": sum(components.values()),
        "rule_version": rule_version,
        "evidence_ids": list(evidence_ids),
        "interpretation": "Policy preference points, not a predicted learning gain.",
    }
