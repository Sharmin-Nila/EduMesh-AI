"""Exact BDT-to-crore presentation of a verified planning result."""

from collections import Counter

from edumesh.optimizer import LEVELS


CRORE = 10_000_000


def budget_distribution(run):
    result = run["result"]
    if not result.get("verified") or result.get("selected") is None:
        raise ValueError("A verified feasible portfolio is required")
    budget = run["problem"]["budget"]
    lines = [
        ("Protected salary", budget["salary"], "Protected"),
        ("Other protected costs", budget["protected"], "Protected"),
        ("Existing commitments", budget["commitments"], "Protected"),
        ("Reserve", budget["reserve"], "Protected"),
        ("Selected projects", result["spent"], "Allocated"),
        ("Unallocated balance", result["unallocated"], "Available"),
    ]
    total = budget["total"]
    if sum(amount for _, amount, _ in lines) != total:
        raise ValueError("Budget lines do not reconcile to the total")
    return [
        {"Item": name, "BDT": amount, "Crore BDT": round(amount / CRORE, 2),
         "Share of total (%)": round(100 * amount / total, 2) if total else 0,
         "Type": kind, "Order": index}
        for index, (name, amount, kind) in enumerate(lines)
    ]


def level_distribution(run):
    result = run["result"]
    if not result.get("verified") or result.get("selected") is None:
        raise ValueError("A verified feasible portfolio is required")
    chosen = set(result["selected"])
    counts = Counter(row["level"] for row in run["problem"]["projects"] if row["id"] in chosen)
    return [
        {"Education level": level.title(), "Projects": counts[level],
         "Crore BDT": round(result["by_level"][level] / CRORE, 2),
         "Share of project funds (%)": round(
             100 * result["by_level"][level] / result["spent"], 2) if result["spent"] else 0}
        for level in LEVELS
    ]


def selected_projects(run):
    selected = set(run["result"]["selected"] or ())
    return [
        {"ID": row["id"], "Project": row["name"], "Level": row["level"].title(),
         "Crore BDT": round(row["cost"] / CRORE, 2),
         "Policy points": row["points"], "Why eligible": row["reason"]}
        for row in run["problem"]["projects"] if row["id"] in selected
    ]


def category_distribution(run):
    result = run["result"]
    if not result.get("verified") or result.get("selected") is None:
        raise ValueError("A verified feasible portfolio is required")
    selected = set(result["selected"])
    amounts = Counter()
    counts = Counter()
    for row in run["problem"]["projects"]:
        if row["id"] in selected:
            amounts[row["category"]] += row["cost"]
            counts[row["category"]] += 1
    if sum(amounts.values()) != result["spent"]:
        raise ValueError("Project category totals do not reconcile")
    return [
        {"Project purpose": name.replace("_", " ").title(),
         "Projects": counts[name], "Crore BDT": round(amount / CRORE, 2)}
        for name, amount in sorted(amounts.items(), key=lambda pair: (-pair[1], pair[0]))
    ]
