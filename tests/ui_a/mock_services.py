"""Temporary stand-in for app/services.py. Returns fixed MOCK results only."""

from copy import deepcopy

import mock_data
from mock_registry import CASES, COLUMNS


def _lookup(results, key, label):
    if key not in results:
        raise LookupError(f"No mock {label} for {key!r}")
    return deepcopy(results[key])


class MockServices:
    def global_overview(self, filters):
        return deepcopy(mock_data.OVERVIEW)

    def country_profile(self, code):
        return _lookup(mock_data.PROFILES, code, "country profile")

    def registry_template(self):
        return deepcopy(COLUMNS)

    def validate_registry(self, records):
        for tables, result in CASES.values():
            if records == tables:
                return deepcopy(result)
        return {
            "status": "UNAVAILABLE",
            "message": (
                "The mock service only knows the demo cases, so these records "
                "were not checked. Real validation needs the connected service."
            ),
        }

    def budget_history(self, filters):
        level = filters.get("education_level", "all")
        if level not in mock_data.BUDGET:
            return {
                "status": "UNAVAILABLE",
                "message": f"Budget history is missing for the {level} level.",
            }
        return deepcopy(mock_data.BUDGET[level])

    def diagnose(self, snapshot_id):
        return _lookup(mock_data.DIAGNOSE, snapshot_id, "diagnosis")

    def research_skills(self, snapshot_id):
        return _lookup(mock_data.RESEARCH, snapshot_id, "research result")

    def metric_library(self):
        return deepcopy(mock_data.LIBRARY)

    def model_results(self):
        return deepcopy(mock_data.MODELS)
