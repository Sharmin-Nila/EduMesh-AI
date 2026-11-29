"""EduMesh's guided Streamlit application.

Run from the repository root with: python -m streamlit run app/Home.py
Historical signals and fictional planning cases are computed locally.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from app.demo.registry import CASES
from app.guided import PAGES
from app.local_services import LocalServices
from app.views.intelligence import (
    budget_history, diagnosis, efficiency, overview, registry, research_skills,
)
from app.views.planning import (
    approval_impact, budget_input, explanations, optimize, projects, resources, scenarios,
)


NAVIGATION = ("Start here", "Plan inputs", "Budget distribution", "Explain choices", "Data & methods")
DETAILS = {
    "Global education trends": overview,
    "Country comparison and model checks": diagnosis,
    "Institution registry": registry,
    "Local efficiency and metric definitions": efficiency,
    "Research and skills": research_skills,
    "Budget history coverage": budget_history,
    "Project catalogue": projects,
    "Resource reuse": resources,
    "Portfolio details": optimize,
    "Scenario comparison": scenarios,
    "Decision evidence": explanations,
    "Review and impact tracking": approval_impact,
    "Budget arithmetic": budget_input,
}

DEFAULT_CONTEXT = {
    "country": "BGD",
    "snapshot_id": None,
    "plan_id": None,
    "plan_version": None,
    "run_id": None,
    "currency": "BDT",
    "display_units": "crore",
    "data_mode": "CONNECTED",
    "planning_preview_scenario": "baseline",
    "planning_preview_pending": False,
    "registry_draft_changed": False,
}


def _context():
    context = st.session_state.setdefault("context", {})
    for key, value in DEFAULT_CONTEXT.items():
        context.setdefault(key, value)
    return context


def _load_registry_case(case_name, context):
    registry.load_draft(CASES[case_name][0])
    context["run_id"] = None
    context["registry_draft_changed"] = True


def _sidebar(context):
    destination = context.pop("navigate_to", None)
    if destination in NAVIGATION:
        st.session_state["edumesh_page"] = destination
    st.sidebar.markdown("## EduMesh AI")
    st.sidebar.caption("Education investment decision support")
    page = st.sidebar.radio("Follow the decision", NAVIGATION, key="edumesh_page")
    st.sidebar.divider()
    if page == "Data & methods":
        detail = st.sidebar.selectbox("Inspect detail", list(DETAILS), key="edumesh_detail")
        if detail == "Institution registry":
            case_name = st.sidebar.selectbox("Example registry", list(CASES))
            st.sidebar.button("Load example records", on_click=_load_registry_case,
                              args=(case_name, context))
        st.sidebar.caption(f"Registry snapshot: {context['snapshot_id'] or 'not validated'}")
        if context["registry_draft_changed"]:
            st.sidebar.warning("Registry edits need validation to create a new snapshot.")
        return page, detail
    scenario = context.get("planning_preview_scenario", "baseline")
    st.sidebar.caption("Current plan: reference example" if scenario == "baseline"
                       else "Current plan: recalculated scenario")
    st.sidebar.warning("Fictional planning inputs · no spending approval")
    return page, None


def main():
    st.set_page_config(
        page_title="EduMesh AI · Explainable education planning",
        page_icon="📚",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    context = _context()
    services = LocalServices(context)
    page, detail = _sidebar(context)

    st.caption("HACKHIVE · TEAM 10 ALYTICS · EDUCATION TRACK")
    st.title("EduMesh AI")
    st.markdown("**Invest smarter. Learn better. Use resources responsibly.**")
    if page == "Data & methods":
        st.caption(
            "Historical extracts, registry checks and detailed calculations. The planning "
            "example uses fictional inputs and a separate budget scope."
        )
        DETAILS[detail].render(services, context)
    else:
        PAGES[page](services, context)

    st.divider()
    st.caption(
        "Historical country patterns are context, not proof of a local need. "
        "Policy points are not predicted learning gains."
    )


if __name__ == "__main__":
    main()
