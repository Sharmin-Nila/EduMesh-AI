"""Standalone UI A preview retained for focused screen development.

Run from the repository root:
    python -m streamlit run tests/ui_a/preview.py
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for path in (HERE, HERE.parents[1]):  # this folder and the repository root
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import streamlit as st

from app.views.intelligence import (
    budget_history,
    diagnosis,
    efficiency,
    overview,
    registry,
    research_skills,
)
from app.demo.registry import CASES
from mock_services import MockServices

SCREENS = {
    "A1 Global overview": overview,
    "A2 Country diagnosis": diagnosis,
    "A3 Institution registry": registry,
    "A4 Budget history": budget_history,
    "A5 Efficiency": efficiency,
    "A6 Research and skills": research_skills,
}

# Keys follow the shared context listed in the team plan.
DEFAULT_CONTEXT = {
    "country": "BGD",
    "snapshot_id": "DEMO-SNAPSHOT",
    "plan_id": None,
    "plan_version": None,
    "run_id": None,
    "currency": "BDT",
    "display_units": "crore",
    "data_mode": "MOCK",
}

st.set_page_config(page_title="EduMesh AI — UI A preview", layout="wide")
context = st.session_state.setdefault("context", dict(DEFAULT_CONTEXT))

st.sidebar.title("EduMesh AI")
choice = st.sidebar.radio("Screen", list(SCREENS))
st.sidebar.warning("MOCK mode: preview with simulated data.", icon="⚠️")

if SCREENS[choice] is registry:
    case = st.sidebar.selectbox("Demo case", list(CASES), key="demo_case")
    st.sidebar.button(
        "Load demo case",
        key="load_demo_case",
        on_click=lambda: registry.load_draft(CASES[st.session_state["demo_case"]][0]),
    )

SCREENS[choice].render(MockServices(), context)
