"""Standalone Planning UI preview for Member 3."""
import json
from pathlib import Path

import streamlit as st

from app.views.planning import (
    approval_impact, budget_input, explanations, optimize, projects, resources, scenarios,
)


class PlanningPreviewServices:
    """Local fixture adapter pending the team's shared service contract."""

    def __init__(self):
        fixture_path = Path(__file__).with_name("preview_fixtures.json")
        self.fixture_path = fixture_path
        self.data = None

    def planning_fixture(self):
        if self.data is None:
            self.data = json.loads(self.fixture_path.read_text(encoding="utf-8"))
        return self.data


def render(services, context):
    st.title("Education budget planning")
    st.info("MOCK · Simulated inputs and reference results")
    try:
        data = services.planning_fixture()
    except (OSError, ValueError):
        st.error("The Planning preview fixture could not be loaded.")
        return
    pending_notice = st.empty()
    tabs = st.tabs([
        "Budget", "Projects", "Resource reuse", "Portfolio",
        "Scenarios", "Explanations", "Review and impact",
    ])
    # Apply scenario changes before rendering any view that reads the active result.
    with tabs[4]:
        scenarios.render(services, context)
    if context["planning_preview_pending"]:
        pending_notice.warning("Scenario changed. Load its reference result in the Scenarios tab.")
    views = (budget_input, projects, resources, optimize, None, explanations, approval_impact)
    for tab, view in zip(tabs, views):
        if view is not None:
            with tab:
                view.render(services, context)
    st.caption(data["source"])


if __name__ == "__main__":
    st.set_page_config(page_title="EduMesh · Planning preview", layout="wide")
    render(PlanningPreviewServices(), st.session_state)
