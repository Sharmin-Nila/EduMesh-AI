"""Top header navigation bar, contextual status pill, help guide and module sub-navigation."""

from __future__ import annotations

import streamlit as st

from app import ui

NAV_ITEMS = (
    ("overview", "Overview"),
    ("global_insights", "Global Insights"),
    ("local_planning", "Local Planning"),
    ("recommendation", "Recommendation"),
    ("explain_compare", "Explain & Compare"),
    ("reports_methods", "Reports & Methods"),
)

NAV_IDS = tuple(item[0] for item in NAV_ITEMS)


def navigate(context: dict, section: str, subtab: str | None = None, **extras):
    """Queue navigation to a top-level section (and optional subtab)."""
    if section in NAV_IDS:
        context["navigate_to"] = section
    if subtab is not None:
        st.session_state[f"em_sub_{section}"] = subtab
    for key, value in extras.items():
        st.session_state[key] = value


def active_section(context: dict) -> str:
    dest = context.pop("navigate_to", None)
    if dest in NAV_IDS:
        st.session_state["em_active_section"] = dest
    current = st.session_state.setdefault("em_active_section", "overview")
    if current not in NAV_IDS:
        current = st.session_state["em_active_section"] = "overview"
    return current


def _set_section(section: str):
    st.session_state["em_active_section"] = section


def _status_chip(context: dict) -> tuple[str, str]:
    run = context.get("custom_scenario")
    if context.get("registry_draft_changed") or context.get("plan_stale"):
        if run:
            return ("Inputs changed · Recalculate", "warn")
    if run and run.get("result", {}).get("verified"):
        origin = "Self-reported" if run.get("scenario_origin") == "USER_ENTERED" else "Sample"
        return (f"{origin} plan ready", "ok")
    if st.session_state.get("plan_draft"):
        return ("Draft in progress", "info")
    return ("Public historical explorer", "demo")


def render_header(context: dict, current: str):
    """Render the sticky top header with brand, 6 primary links, status chip and Help popover."""
    with st.container(key="em-header"):
        left, center, right = st.columns([1.6, 6.2, 1.9], vertical_alignment="center")
        with left:
            ui.html(
                f'<div class="em-brand">{ui.LOGO}'
                '<div><div class="em-brand-name">EduMesh <span>AI</span></div>'
                '<div class="em-brand-sub">Global Budget Intelligence</div></div></div>'
            )
        with center:
            with st.container(key="em-nav", horizontal=True, horizontal_alignment="center"):
                for nav_id, label in NAV_ITEMS:
                    st.button(
                        label,
                        key=f"nav-{nav_id}",
                        type="secondary",
                        on_click=_set_section,
                        args=(nav_id,),
                    )
        with right:
            with st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center"):
                text, tone = _status_chip(context)
                ui.html(f'<span class="em-chip {tone}"><i></i>{text}</span>')
                with st.popover("Help"):
                    st.markdown("#### Quick guide to EduMesh AI")
                    st.markdown(
                        "1. **Global Insights** — Explore 217 countries and 49 real education indicators with no upload needed.\n"
                        "2. **Local Planning** — Set up a budget, protect salaries, add institutions & needs, and run the optimizer.\n"
                        "3. **Recommendation** — Review full budget accounting, funded vs deferred projects, and circular reuse (SDG 12).\n"
                        "4. **Explain & Compare** — Inspect 30-point policy scores, counterfactual trade-offs, and what-if scenarios.\n"
                        "5. **Reports & Methods** — Export Markdown/CSV/JSON plans, record human review, and browse all 35 V4 metrics."
                    )
                    st.caption(
                        "Decision support only: the optimizer maximizes a transparent 30-point policy rubric under hard "
                        "constraints. It does not predict learning gains or legally authorize spending."
                    )


def subnav(section_id: str, tabs: list[tuple[str, str]]) -> str:
    """Render conditional sub-navigation pills so only the active sub-view executes on rerun."""
    state_key = f"em_sub_{section_id}"
    valid = [tab_id for tab_id, _ in tabs]
    current = st.session_state.setdefault(state_key, valid[0])
    if current not in valid:
        current = st.session_state[state_key] = valid[0]

    def _pick(target: str):
        st.session_state[state_key] = target

    with st.container(key="em-subnav", horizontal=True):
        for tab_id, label in tabs:
            st.button(
                label,
                key=f"sub-{tab_id}",
                type="secondary",
                on_click=_pick,
                args=(tab_id,),
            )
    return st.session_state[state_key]
