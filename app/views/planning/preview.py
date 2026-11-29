"""Standalone Planning view backed by the local reference solver."""

import streamlit as st

from app.local_services import LocalServices
from app.views.planning import (
    approval_impact, budget_input, explanations, optimize, projects, resources, scenarios,
)


def render(services, context):
    st.title("Education budget planning")
    st.info("LOCAL BACKEND · Fictional V4 planning inputs")
    try:
        data = services.planning_fixture()
    except (OSError, ValueError):
        st.error("The planning reference could not be loaded.")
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
        pending_notice.warning("Scenario changed. Solve it in the Scenarios tab.")
    views = (budget_input, projects, resources, optimize, None, explanations, approval_impact)
    for tab, view in zip(tabs, views):
        if view is not None:
            with tab:
                view.render(services, context)
    st.caption(data["source"])


if __name__ == "__main__":
    st.set_page_config(page_title="EduMesh · Planning preview", layout="wide")
    context = st.session_state.setdefault("context", {})
    context.setdefault("planning_preview_scenario", "baseline")
    context.setdefault("planning_preview_pending", False)
    render(LocalServices(context), context)
