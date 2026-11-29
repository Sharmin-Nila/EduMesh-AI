"""UI-only mock service facade, pending the backend integration stage."""

from copy import deepcopy
import json
from pathlib import Path

from app.demo import data, registry


PLANNING_FIXTURE = Path(__file__).parent / "views" / "planning" / "preview_fixtures.json"


def _lookup(results, key, label):
    if key not in results:
        raise LookupError(f"No mock {label} for {key!r}")
    return deepcopy(results[key])


class MockServices:
    """Return fixed simulated UI results; never claim to validate live inputs."""

    def __init__(self):
        self._planning = None

    def global_overview(self, filters):
        return deepcopy(data.OVERVIEW)

    def country_profile(self, code):
        return _lookup(data.PROFILES, code, "country profile")

    def registry_template(self):
        return deepcopy(registry.COLUMNS)

    def validate_registry(self, records):
        for tables, result in registry.CASES.values():
            if records == tables:
                return deepcopy(result)
        return {
            "status": "UNAVAILABLE",
            "message": (
                "The mock service only knows the demo cases. These records were "
                "not checked; validation needs the future connected service."
            ),
        }

    def budget_history(self, filters):
        level = filters.get("education_level", "all")
        if level not in data.BUDGET:
            return {
                "status": "UNAVAILABLE",
                "message": f"Budget history is missing for the {level} level.",
            }
        return deepcopy(data.BUDGET[level])

    def diagnose(self, snapshot_id):
        return _lookup(data.DIAGNOSE, snapshot_id, "diagnosis")

    def research_skills(self, snapshot_id):
        return _lookup(data.RESEARCH, snapshot_id, "research result")

    def metric_library(self):
        return deepcopy(data.LIBRARY)

    def model_results(self):
        return deepcopy(data.MODELS)

    def planning_fixture(self):
        if self._planning is None:
            self._planning = json.loads(PLANNING_FIXTURE.read_text(encoding="utf-8"))
        return deepcopy(self._planning)
