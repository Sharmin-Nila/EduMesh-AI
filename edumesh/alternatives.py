"""Distinct, verified alternatives under one exact planning scope."""

from hashlib import sha256
import json

from edumesh.optimizer import solve_portfolio


def _identifier(problem_hash, force, exclude, selected):
    payload = {"problem": problem_hash, "force": sorted(force),
               "exclude": sorted(exclude), "selected": sorted(selected)}
    return sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:12]


def top_alternatives(problem, baseline, *, limit=3):
    """Return the best distinct one-change portfolios beside the optimum.

    Each option is re-solved with one selected project excluded or one eligible
    deferred project required. Scores are policy points, never learning gains.
    """
    if not baseline.get("verified") or baseline.get("selected") is None:
        return []
    chosen = set(baseline["selected"])
    required = set(problem.get("required", ()))
    options = []
    seen = {frozenset(chosen)}
    for project in problem["projects"]:
        pid = project["id"]
        if pid in chosen:
            if pid in required:
                continue
            force, exclude = (), (pid,)
            prompt = f"Plan without {project['name']}"
        elif project["eligible"]:
            force, exclude = (pid,), ()
            prompt = f"Plan including {project['name']}"
        else:
            continue
        result = solve_portfolio(problem, force=force, exclude=exclude)
        if not result.get("verified") or result["selected"] is None:
            continue
        selection = frozenset(result["selected"])
        if selection in seen:
            continue
        seen.add(selection)
        options.append({
            "label": prompt, "trigger_project_id": pid,
            "force": list(force), "exclude": list(exclude),
            "result": result,
            "option_id": _identifier(result["input_hash"], force, exclude, selection),
            "added": sorted(selection - chosen),
            "removed": sorted(chosen - selection),
        })
    options.sort(key=lambda option: (
        -option["result"]["points"], option["result"]["spent"],
        option["label"],
    ))
    return options[:limit]
