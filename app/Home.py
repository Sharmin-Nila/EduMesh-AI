"""EduMesh's five-workspace local decision-support application.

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
from app.local_services import LocalServices
from app.views.intelligence import (
    budget_history, diagnosis, efficiency, overview, registry, research_skills,
)
from app.views.planning import (
    approval_impact, budget_input, explanations, optimize, projects, resources, scenarios,
)


WORKSPACES = {
    "Overview": (
        "Explore historical education signals and their data coverage.",
        {"Global education": overview},
    ),
    "Diagnosis": (
        "Compare countries and inspect local learning, capacity, and research needs.",
        {
            "Country comparison": diagnosis,
            "Institution efficiency": efficiency,
            "Research and skills": research_skills,
        },
    ),
    "Budget & registry": (
        "Review protected spending, enter institution records, and inspect budget evidence.",
        {
            "Budget draft": budget_input,
            "Institution registry": registry,
            "Budget history": budget_history,
        },
    ),
    "Optimize & circular": (
        "Examine candidate projects, resource reuse, portfolio results, and scenarios.",
        {
            "Project catalogue": projects,
            "Resource reuse": resources,
            "Portfolio": optimize,
            "Scenario lab": scenarios,
        },
    ),
    "Evidence & approval": (
        "Trace a decision, export the simulated plan and record human review.",
        {
            "Decision explanations": explanations,
            "Review and impact": approval_impact,
        },
    ),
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
    st.sidebar.markdown("## EduMesh AI")
    st.sidebar.caption("Education investment decision support")
    st.sidebar.warning("LOCAL BACKEND · Planning inputs are fictional")
    workspace = st.sidebar.radio("Workspace", list(WORKSPACES), key="edumesh_workspace")
    description, views = WORKSPACES[workspace]
    view_name = st.sidebar.radio(
        "View", list(views), key=f"edumesh_view_{workspace.replace(' ', '_')}",
    )
    st.sidebar.divider()
    if view_name == "Institution registry":
        case_name = st.sidebar.selectbox("Demo registry case", list(CASES))
        st.sidebar.button(
            "Load case into editor",
            on_click=_load_registry_case,
            args=(case_name, context),
        )
    st.sidebar.caption(f"Registry snapshot: {context['snapshot_id'] or 'not validated'}")
    if context["registry_draft_changed"]:
        st.sidebar.warning(
            "Registry draft changed. The snapshot shown above is the previous "
            "validated case until this draft is validated."
        )
    if workspace in ("Optimize & circular", "Evidence & approval"):
        st.sidebar.caption(
            "Planning uses the fictional V4 reference scope. Its payroll and institution "
            "scope differ from the sample registry; validate the full scope for a live plan."
        )
    return workspace, description, view_name, views[view_name]


def main():
    st.set_page_config(
        page_title="EduMesh AI · Education investment planning",
        page_icon="📚",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    context = _context()
    services = LocalServices(context)
    workspace, description, view_name, view = _sidebar(context)

    st.caption("HACKHIVE · TEAM 10 ALYTICS · EDUCATION TRACK")
    st.title("EduMesh AI")
    st.markdown("**Invest smarter. Learn better. Use resources responsibly.**")
    st.info(
        "LOCAL BACKEND — Historical models and the CP-SAT portfolio run from supplied "
        "data and the fictional V4 reference case. No simulated allocation authorizes expenditure."
    )
    st.caption(f"{workspace} / {view_name} · {description}")

    if workspace == "Overview":
        with st.container(border=True):
            st.markdown("**The decision path**")
            st.write(
                "Diagnose the evidence → verify local needs → protect obligations → "
                "compare investments and reuse → explain a draft for human review."
            )
    elif workspace in ("Optimize & circular", "Evidence & approval"):
        if context["planning_preview_pending"]:
            st.warning("A different reference scenario is selected. Load it in Scenario lab.")
        st.caption(
            "Planning uses a separate fictional reference scope. Scenario changes trigger "
            "a new solve; the sample registry is not a complete budget scope."
        )

    view.render(services, context)

    st.divider()
    st.caption(
        "EduMesh supports review of education investments. Country signals are not "
        "institution-level proof; no simulated result authorizes expenditure."
    )


if __name__ == "__main__":
    main()
