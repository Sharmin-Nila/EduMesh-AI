"""Re-solved marginal explanations for an exact portfolio snapshot."""

from edumesh.optimizer import solve_portfolio


def explain_project(problem, result, project_id, *, base_force=(), base_exclude=()):
    projects = {row["id"]: row for row in problem["projects"]}
    if project_id not in projects:
        raise KeyError(project_id)
    if not result.get("verified") or result.get("selected") is None:
        return {"status": "UNAVAILABLE", "reason": "A verified portfolio is required."}
    project = projects[project_id]
    selected = project_id in result["selected"]
    if project_id in set(base_force) | set(base_exclude):
        return {"status": "UNAVAILABLE", "project_id": project_id,
                "reason": "This project defines the selected alternative. Switch to the main recommendation to test the opposite choice."}
    if selected and project_id in problem.get("required", ()):
        return {"status": "UNAVAILABLE", "project_id": project_id,
                "reason": "This mandatory project cannot be excluded under the current safety rule.",
                "evidence_ids": project.get("evidence_ids", [])}
    alternative = solve_portfolio(
        problem, exclude=(*base_exclude, project_id) if selected else tuple(base_exclude),
        force=tuple(base_force) if selected else (*base_force, project_id),
    )
    if not alternative.get("verified"):
        return {"status": "UNAVAILABLE", "project_id": project_id,
                "reason": f"The alternative solve is {alternative['status']}.",
                "evidence_ids": project.get("evidence_ids", [])}
    before, after = set(result["selected"]), set(alternative["selected"])
    return {
        "status": "COMPUTED", "project_id": project_id, "selected": selected,
        "input_hash": result["input_hash"], "alternative_input_hash": alternative["input_hash"],
        "project_points": project["points"], "project_cost_bdt": project["cost"],
        "portfolio_points": result["points"], "alternative_points": alternative["points"],
        "portfolio_spend_bdt": result["spent"], "alternative_spend_bdt": alternative["spent"],
        "opportunity_cost_points": max(0, result["points"] - alternative["points"]),
        "added": sorted(after - before), "removed": sorted(before - after),
        "evidence_ids": project.get("evidence_ids", []),
        "limitations": "Rubric point difference between optimized alternatives, not a causal learning effect.",
    }
