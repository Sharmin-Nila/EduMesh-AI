"""A1 · Overview / Start page — orient any first-time user in under 30 seconds."""

from __future__ import annotations

import streamlit as st

from app import ui
from app.components.header import navigate
from app.demo.portfolio_registry import demo_registry
from app.views.intelligence import registry as registry_view
from edumesh import global_data as gd
from edumesh.demo import CAPS_CRORE, FLOORS_CRORE
from edumesh.diagnose import fit_lcg


def _run_guided_sample(services, context):
    snapshot = services.reset_demo_registry()
    registry_view.load_draft(demo_registry())
    context["registry_draft_changed"] = False
    context["registry_editor_refresh_required"] = False
    context["currency"] = "BDT"
    context["display_units"] = "crore"
    context["plan_name"] = "Guided reference example"
    context["plan_scope"] = "District / multi-level sample"
    context["country"] = "BGD"
    services.solve_registry_plan(
        selected_ids=[row["institution_id"] for row in snapshot["records"]["institutions"]],
        total_crore=100,
        protected_crore=10,
        commitments_crore=0,
        reserve_crore=5,
        supplemental_inputs={},
        floors=FLOORS_CRORE,
        caps=CAPS_CRORE,
    )
    navigate(context, "recommendation", subtab="rec_summary")
    st.rerun()


def render(services, context):
    cov = gd.coverage_summary()
    oos_2019 = gd.world_out_of_school(2019)
    lcg_summary, _ = fit_lcg()

    # Hero banner
    ui.html(
        """
        <div class="em-hero">
          <div class="em-hero-grid">
            <div>
              <div class="em-eyebrow">Explainable Education Budget Intelligence · SDG 4 &amp; SDG 12</div>
              <h1>Make every education investment count.</h1>
              <p>Explore global education evidence across 217 countries, protect essential salaries and obligations,
              allocate scarce funds transparently, and explain every funded and deferred choice.</p>
            </div>
            <div class="em-hero-art" aria-hidden="true">
              <div class="em-flow">
                <div class="em-flow-row"><span class="n">1</span><div><div class="t">Global &amp; local evidence</div><div class="d">Real historical indicators · verified local records</div></div></div>
                <div class="em-flow-row"><span class="n">2</span><div><div class="t">Protect essential obligations</div><div class="d">Salaries, commitments &amp; reserve locked first</div></div></div>
                <div class="em-flow-row"><span class="n">3</span><div><div class="t">Constrained optimization</div><div class="d">30-point policy rubric · circular reuse (SDG 12)</div></div></div>
                <div class="em-flow-row"><span class="n">4</span><div><div class="t">Transparent trade-offs</div><div class="d">Counterfactuals · verified audit &amp; exports</div></div></div>
              </div>
              <div class="em-bar">
                <span style="width:55%;background:#94A3B8"></span>
                <span style="width:15%;background:#F59E0B"></span>
                <span style="width:28.98%;background:#5EEAD4"></span>
                <span style="width:1.02%;background:#E2E8F0"></span>
              </div>
              <div class="em-legend">
                <span><i style="background:#94A3B8"></i>Protected salary</span>
                <span><i style="background:#F59E0B"></i>Protected &amp; reserve</span>
                <span><i style="background:#5EEAD4"></i>Selected projects</span>
                <span><i style="background:#E2E8F0"></i>Unallocated</span>
              </div>
            </div>
          </div>
        </div>
        """
    )

    # Primary actions
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("Start planning →", type="primary", use_container_width=True, key="ov_start"):
            st.session_state["wizard_step"] = 0
            navigate(context, "local_planning")
            st.rerun()
    with c2:
        if st.button("Try guided example", use_container_width=True, key="ov_demo"):
            _run_guided_sample(services, context)
    with c3:
        if st.button("Explore global data", use_container_width=True, key="ov_global"):
            navigate(context, "global_insights", subtab="gi_map")
            st.rerun()

    # Resume banner if a verified run is already in session
    run = context.get("custom_scenario")
    if run and run.get("result", {}).get("verified") and not context.get("plan_stale"):
        with ui.card("ov-resume", soft=True):
            left, right = st.columns([3.5, 1.5], vertical_alignment="center")
            with left:
                name = context.get("plan_name") or (
                    "Self-reported plan" if run.get("scenario_origin") == "USER_ENTERED" else "Guided reference example"
                )
                st.markdown(
                    f"**Active plan ready:** {name} · {len(run['result']['selected'])} projects funded · "
                    f"{ui.money(run['result']['spent'], currency=ui.currency_code(context, run), context=context)} allocated."
                )
            with right:
                if st.button("Open recommendation →", type="primary", use_container_width=True, key="ov_resume_btn"):
                    navigate(context, "recommendation", subtab="rec_summary")
                    st.rerun()

    # 4 computed platform coverage KPIs
    ui.kpis([
        {
            "label": "Countries & territories",
            "value": f"{cov['countries']}",
            "note": "Real observations with aggregates separated cleanly",
            "tone": "#0F766E",
            "icon": "🌍",
        },
        {
            "label": "Historical indicators",
            "value": f"{cov['indicators']}",
            "note": "Access, learning, equity, spending, teachers, skills & R&D",
            "tone": "#2563EB",
            "icon": "📊",
        },
        {
            "label": "Data coverage",
            "value": f"{cov['first_year']}–{cov['last_year']}",
            "note": f"{cov['observations']:,} nonmissing country-year observations",
            "tone": "#7C3AED",
            "icon": "🗓️",
        },
        {
            "label": "Decision engine",
            "value": "CP-SAT",
            "unit": "verified",
            "note": "30-point policy rubric · salary protected · 35 V4 metrics",
            "tone": "#D97706",
            "icon": "⚖️",
        },
    ])

    # Evidence teaser: Why different places need different investments
    ui.section(
        "Why different places need different investments",
        "Historical cross-country evidence helps identify questions worth investigating locally — never to replace local school records.",
    )
    ev1, ev2 = st.columns(2)
    with ev1:
        with ui.card("ov-ev-access"):
            ui.html(ui.status_badge("HISTORICAL"))
            ui.card_title("Access & out-of-school pressure", "Historical global scope · primary and secondary school age")
            oos_text = f"{oos_2019 / 1_000_000:,.2f} million" if oos_2019 else "Unavailable"
            ui.html(
                f'<div class="em-kpi-value" style="margin:.45rem 0 .25rem">{oos_text}</div>'
                '<div class="em-small">Children, adolescents and youth of primary and secondary school age were out of school globally in <b>2019</b> (supplied UIS / OWID historical extract).</div>'
                '<div class="em-meaning">Where access is still incomplete, safe seat capacity, teacher supply and retention require local inspection before expansion.</div>'
            )
            st.write("")
            if st.button("Explore on Global Map →", use_container_width=True, key="ov_go_map"):
                st.session_state["gi_map_indicator"] = "out_of_school_total"
                navigate(context, "global_insights", subtab="gi_map")
                st.rerun()
    with ev2:
        with ui.card("ov-ev-learning"):
            ui.html(ui.status_badge("HISTORICAL"))
            ui.card_title("Enrolment alone does not guarantee learning", "Historical cross-country benchmark · mixed-year cohort")
            ui.html(
                f'<div class="em-kpi-value" style="margin:.45rem 0 .25rem">{lcg_summary["below_minus_one_year"]} of {lcg_summary["sample"]} countries</div>'
                f'<div class="em-small">Recorded learning-adjusted schooling more than <b>1.0 year below</b> the historical enrolment benchmark (R² = {lcg_summary["r_squared"]:.2f}, descriptive OLS).</div>'
                '<div class="em-meaning">When seats exist but learning lags, practical delivery, lab repair, teacher support and reusable materials deserve scrutiny.</div>'
            )
            st.write("")
            if st.button("Compare countries →", use_container_width=True, key="ov_go_cmp"):
                navigate(context, "global_insights", subtab="gi_compare")
                st.rerun()

    # How it works — 4 steps
    ui.section("How EduMesh AI works", "A transparent sequence from evidence to an auditable recommendation.")
    ui.html(
        """
        <div class="em-steps">
          <div class="em-step"><span class="num">1</span><h4>Understand the context</h4><p>Inspect global indicators, peer medians and challenge flags across 217 countries without uploading anything.</p></div>
          <div class="em-step"><span class="num">2</span><h4>Enter budget &amp; institutions</h4><p>Start with the guided example or enter your own institutions, safe seats, facilities, reusable stock and payroll.</p></div>
          <div class="em-step"><span class="num">3</span><h4>Generate a recommendation</h4><p>Protect salaries and obligations first, then optimize eligible investments with circular reuse (SDG 12).</p></div>
          <div class="em-step"><span class="num">4</span><h4>Inspect reasons &amp; export</h4><p>Examine 30-point policy scores, test counterfactual alternatives, record human review and download reports.</p></div>
        </div>
        """
    )

    ui.callout(
        "EduMesh AI is a transparent decision-support tool. Historical country patterns never prove a local school need, "
        "policy scores are stated preferences (not predicted learning gains), and recorded reviews do not legally authorize expenditure.",
        kind="note",
        title="Scope & decision boundary",
    )

    q1, q2, q3 = st.columns(3)
    with q1:
        if st.button("Browse 35 V4 metric definitions", use_container_width=True, key="ov_metrics"):
            navigate(context, "reports_methods", subtab="rm_metrics")
            st.rerun()
    with q2:
        if st.button("Inspect data sources & coverage", use_container_width=True, key="ov_sources"):
            navigate(context, "reports_methods", subtab="rm_sources")
            st.rerun()
    with q3:
        if st.button("See models & methodology", use_container_width=True, key="ov_models"):
            navigate(context, "reports_methods", subtab="rm_models")
            st.rerun()
