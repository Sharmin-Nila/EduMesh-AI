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

from app.pages import PAGES
from app.local_services import LocalServices
from app.ui import apply_theme


NAVIGATION = tuple(PAGES)
JOURNEY = ("Home", "Plan a Budget", "Recommended Allocation", "Explain & Compare", "Review & Reports")
EXPLORE = tuple(page for page in NAVIGATION if page not in JOURNEY)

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


def _sidebar(context):
    destination = context.pop("navigate_to", None)
    if destination in NAVIGATION:
        st.session_state["edumesh_active_page"] = destination
    active = st.session_state.setdefault("edumesh_active_page", "Home")
    if active not in NAVIGATION:
        active = st.session_state["edumesh_active_page"] = "Home"
    st.sidebar.markdown("## EduMesh AI")
    st.sidebar.caption("Education budget planning")
    st.sidebar.markdown("**YOUR PLAN**")
    for page in JOURNEY:
        st.sidebar.button(page, key=f"nav_{page}", use_container_width=True,
                          type="primary" if active == page else "secondary",
                          on_click=_show_page, args=(page,))
    with st.sidebar.expander("Explore data and tools", expanded=active in EXPLORE):
        for page in EXPLORE:
            st.button(page, key=f"nav_{page}", use_container_width=True,
                      type="primary" if active == page else "secondary",
                      on_click=_show_page, args=(page,))
    st.sidebar.divider()
    if context.get("registry_upgrade_notice"):
        st.sidebar.warning(context["registry_upgrade_notice"])
    if context.get("registry_draft_changed") or context.get("plan_stale"):
        st.sidebar.warning("Your inputs changed. Generate an updated plan.")
    elif context.get("custom_scenario", {}).get("result", {}).get("verified"):
        st.sidebar.success("Recommendation ready to review")
    else:
        st.sidebar.info("Start with the guided sample or enter your own scenario.")
    with st.sidebar.expander("Plan details"):
        st.caption("Bangladesh · FY 2026–27 · BDT crore")
        st.caption(f"Registry version: {context.get('snapshot_id') or 'not created'}")
        st.caption(f"Recommendation: {context.get('run_id') or 'not generated'}")
        st.caption("A recommendation supports a human decision; it does not approve spending.")
    return st.session_state["edumesh_active_page"]


def _show_page(page):
    st.session_state["edumesh_active_page"] = page


def main():
    st.set_page_config(
        page_title="EduMesh AI · Explainable education planning",
        page_icon="📚",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    apply_theme()
    context = _context()
    services = LocalServices(context)
    page = _sidebar(context)

    st.caption("EDUMESH AI  /  BANGLADESH PLANNING WORKSPACE")
    PAGES[page](services, context)

    st.divider()
    st.caption(
        "Scenario recommendations use the inputs and rules shown. Historical country patterns "
        "do not prove a local need or predict learning gains."
    )


if __name__ == "__main__":
    main()
