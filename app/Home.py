"""EduMesh AI — Global Explainable Education Budget Intelligence Platform.

Run locally from the repository root with:
    python -m streamlit run app/Home.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from app import ui
from app.components.header import active_section, render_header
from app.local_services import LocalServices
from app.views.global_ui import (
    explain_compare,
    global_insights,
    local_planning_one_page,
    overview,
    recommendation,
    reports_methods,
)

SECTIONS = {
    "overview": overview.render,
    "global_insights": global_insights.render,
    "local_planning": local_planning_one_page.render,
    "recommendation": recommendation.render,
    "explain_compare": explain_compare.render,
    "reports_methods": reports_methods.render,
}

DEFAULT_SUBTAB = {
    "global_insights": "gi_map",
    "recommendation": "rec_summary",
    "explain_compare": "ec_why",
    "reports_methods": "rm_export",
}

DEFAULT_CONTEXT = {
    "country": "BGD",
    "plan_name": "Guided reference example",
    "plan_scope": "District / Municipality",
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


def _context() -> dict:
    context = st.session_state.setdefault("context", {})
    for key, value in DEFAULT_CONTEXT.items():
        context.setdefault(key, value)
    return context


def main():
    st.set_page_config(
        page_title="EduMesh AI · Global Education Budget Intelligence",
        page_icon="🌐",
        layout="wide",
        initial_sidebar_state="collapsed",
    )

    context = _context()
    services = LocalServices(context)
    current = active_section(context)
    active_sub = st.session_state.get(f"em_sub_{current}", DEFAULT_SUBTAB.get(current))

    ui.apply_theme(active_nav=current, active_sub=active_sub)
    render_header(context, current)

    if notice := context.get("registry_upgrade_notice"):
        ui.callout(notice, kind="warn", title="Registry format updated")

    SECTIONS[current](services, context)
    ui.footer()


if __name__ == "__main__":
    main()
