"""E1–E4 · Explain & Compare: Why Selected, Counterfactuals, Scenario Sandbox & Assumptions."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import ui
from app.components.header import navigate, subnav
from app.views.global_ui.recommendation import plan_ready, render_missing_plan_state
from edumesh.optimizer import LEVELS
from edumesh.scenarios import run_scenario

SUBTABS = [
    ("ec_why", "Why This Recommendation"),
    ("ec_whynot", "Why Not Other Options"),
    ("ec_scenarios", "Scenario Comparison"),
    ("ec_limits", "Assumptions & Limitations"),
]

FACTORS = (
    ("Need severity", 10),
    ("Equity priority", 6),
    ("Use of existing resources", 5),
    ("Delivery readiness", 5),
    ("Evidence quality", 4),
)


def _render_why(run, cur, context):
    projects = run["problem"]["projects"]
    selected = set(run["result"]["selected"] or ())
    mandatory = set(run["problem"].get("required") or ())

    by_label = {f"{p['id']} · {p['name']} ({'Funded' if p['id'] in selected else 'Not funded'})": p for p in projects}
    labels = list(by_label)
    pref_id = st.session_state.pop("em_explain_project_id", None)
    default_idx = 0
    if pref_id:
        for idx, p in enumerate(projects):
            if p["id"] == pref_id:
                default_idx = idx
                break
    elif len(projects) > 1:
        default_idx = 1

    chosen_label = st.selectbox("Choose a project to inspect", labels, index=default_idx, key="ec_e1_proj")
    proj = by_label[chosen_label]
    is_picked = proj["id"] in selected
    is_mand = proj["id"] in mandatory

    ui.kpis([
        {"label": "Decision", "value": "Funded ✓" if is_picked else "Not funded", "note": "Mandatory safety rule" if is_mand else "Chosen via 30-pt optimization", "tone": "#166534" if is_picked else "#D97706"},
        {"label": "One-time cost", "value": ui.money(proj["cost"], currency=cur, context=context), "note": f"Level: {ui.LEVEL_LABEL[proj['level']]}", "tone": "#12324A"},
        {"label": "Policy score", "value": f"{proj['points']} / 30", "unit": "pts", "note": "Transparent rubric preference (not a forecast)", "tone": "#0F766E"},
        {"label": "Eligibility", "value": proj["eligibility_status"].replace("_", " ").title(), "note": proj.get("data_status", "SIMULATED"), "tone": "#2563EB"},
    ])

    # Evidence chain
    ui.html(
        f'<div class="em-chain">'
        f'<div><b>1 · Scope &amp; Level</b>{ui.LEVEL_LABEL[proj["level"]]} · {proj["category"].replace("_", " ").title()}</div>'
        f'<div><b>2 · Local Evidence</b>{proj["reason"].capitalize()}</div>'
        f'<div><b>3 · Eligibility</b>{proj["eligibility_status"].replace("_", " ").title()}</div>'
        f'<div><b>4 · Solver Outcome</b>{"Selected in verified portfolio" if is_picked else "Excluded under current constraints"}</div>'
        f"</div>"
    )

    # Five-component score chart
    names = [f[0] for f in FACTORS]
    maxima = [f[1] for f in FACTORS]
    scores = list(proj["components"])
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Maximum possible",
            y=names,
            x=maxima,
            orientation="h",
            marker_color="#E2E8F0",
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Project points",
            y=names,
            x=scores,
            orientation="h",
            marker_color=ui.PRIMARY,
            text=[f"{s} / {m}" for s, m in zip(scores, maxima)],
            textposition="outside",
        )
    )
    fig.update_layout(
        barmode="overlay",
        xaxis=dict(range=[0, 11.5], title="Policy rubric points"),
        yaxis=dict(autorange="reversed", title=None),
    )
    ui.chart_card(
        fig,
        key="ec-e1-scores",
        title=f"What contributed to {proj['name']}'s priority score?",
        subtitle=f"Total = {' + '.join(str(s) for s in scores)} = {sum(scores)} out of 30 points.",
        source="Deterministic 5-factor policy rubric (edumesh/scoring.py)",
        meaning="Policy points express transparent stated priorities (need, equity, resource use, readiness, evidence). They are never ML predictions of learning improvement.",
        height=290,
    )

    # Progressive disclosure drawer: Overview / Calculation / Evidence
    t1, t2, t3 = st.tabs(("Overview & constraints", "Calculation & rules", "Evidence & provenance"))
    with t1:
        if is_mand:
            ui.callout("This project is marked MANDATORY due to an inspected safety defect. Hard safety rules take priority over preference points.", kind="err")
        prereqs = [rule for rule in (run["problem"].get("any_of") or []) if rule[0] == proj["id"]]
        conflicts = [pair for pair in (run["problem"].get("conflicts") or []) if proj["id"] in pair]
        st.markdown(f"- **Prerequisites required:** `{prereqs}`" if prereqs else "- **Prerequisites required:** None")
        st.markdown(f"- **Mutually exclusive conflicts:** `{conflicts}`" if conflicts else "- **Mutually exclusive conflicts:** None")
        st.markdown(f"- **Linked institutions:** {', '.join(proj.get('institution_ids') or ['Scope-wide'])}")
    with t2:
        st.dataframe(
            [
                {"Factor": f[0], "Assigned points": s, "Maximum": f[1]}
                for f, s in zip(FACTORS, scores)
            ],
            hide_index=True,
            width="stretch",
        )
    with t3:
        st.markdown(f"- **Evidence IDs:** `{'`, `'.join(proj.get('evidence_ids') or [])}`")
        st.markdown(f"- **Registry snapshot:** `{run.get('registry_snapshot_id', '—')}`")
        st.markdown(f"- **Exact input hash:** `{run['result']['input_hash']}`")


def _render_whynot(services, run, cur, context):
    projects = run["problem"]["projects"]
    selected = set(run["result"]["selected"] or ())
    names_map = {p["id"]: p["name"] for p in projects}

    by_label = {
        f"{p['id']} · {p['name']} ({'Exclude from plan' if p['id'] in selected else 'Force into plan'})": p
        for p in projects
    }
    labels = list(by_label)
    pref_id = st.session_state.pop("em_whynot_project_id", None)
    default_idx = 0
    if pref_id:
        for idx, p in enumerate(projects):
            if p["id"] == pref_id:
                default_idx = idx
                break
    else:
        for idx, p in enumerate(projects):
            if p["id"] not in selected and p["eligible"]:
                default_idx = idx
                break

    chosen = st.selectbox("Choose a project to test the opposite choice", labels, index=default_idx, key="ec_e2_proj")
    proj = by_label[chosen]
    is_picked = proj["id"] in selected
    action_desc = "Excluding this funded project" if is_picked else "Forcing this deferred project into the plan"

    cf = services.explain_project(context.get("planning_preview_scenario", "custom"), proj["id"])

    if cf["status"] != "COMPUTED":
        ui.callout(cf["reason"], kind="warn", title=f"{action_desc} — counterfactual unavailable")
        st.caption("Ineligible, unverified, mandatory, or infeasible counterfactuals are reported honestly rather than bypassed.")
        return

    delta_pts = cf["alternative_points"] - cf["portfolio_points"]
    delta_cost = cf["alternative_spend_bdt"] - cf["portfolio_spend_bdt"]

    ui.kpis([
        {"label": "Current plan score", "value": f"{cf['portfolio_points']}", "unit": "pts", "note": ui.money(cf["portfolio_spend_bdt"], currency=cur, context=context), "tone": "#0F766E"},
        {"label": "Alternative score", "value": f"{cf['alternative_points']}", "unit": "pts", "note": ui.money(cf["alternative_spend_bdt"], currency=cur, context=context), "tone": "#2563EB"},
        {"label": "Policy score change", "value": f"{delta_pts:+d}", "unit": "pts", "note": "Proven delta under identical objective & constraints", "tone": "#B42318" if delta_pts < 0 else "#166534"},
        {"label": "Project spend change", "value": f"{'+' if delta_cost > 0 else '−' if delta_cost < 0 else ''}{ui.money(abs(delta_cost), currency=cur, context=context)}", "note": "Protected salary remains untouched", "tone": "#64748B"},
    ])

    left, right = st.columns([1.2, 1.0], gap="medium")
    with left:
        fig = go.Figure(
            go.Bar(
                x=["Current plan", "Opposite choice"],
                y=[cf["portfolio_points"], cf["alternative_points"]],
                marker_color=[ui.PRIMARY, "#2563EB"],
                text=[f"{cf['portfolio_points']} pts", f"{cf['alternative_points']} pts"],
                textposition="outside",
            )
        )
        fig.update_layout(yaxis_title="Total policy score (pts)", xaxis_title=None)
        ui.chart_card(
            fig,
            key="ec-e2-cf-bar",
            title=f"Trade-off: {action_desc}",
            subtitle=f"Re-solved with exact same budget, institutions and hard rules.",
            source="CP-SAT counterfactual re-solve (edumesh/explain.py)",
            meaning=cf["limitations"],
            height=300,
        )
    with right:
        with ui.card("ec-e2-changes"):
            ui.card_title("Portfolio changes under opposite choice", "Projects added and displaced by the re-solve")
            added = [f"**{pid}** · {names_map.get(pid, pid)}" for pid in cf["added"]]
            removed = [f"**{pid}** · {names_map.get(pid, pid)}" for pid in cf["removed"]]
            st.markdown("**Added projects:**")
            st.markdown("\n".join(f"- 🟢 {a}" for a in added) if added else "- None")
            st.markdown("**Removed / displaced projects:**")
            st.markdown("\n".join(f"- 🔴 {r}" for r in removed) if removed else "- None")
            st.caption("A lower policy score reflects stated priority trade-offs, NOT a financial loss or predicted learning loss.")


def _render_scenarios(run, cur, u_lbl, context):
    factor = ui.UNITS[ui.unit_key(context)][0]

    # Part 1: Automatic comparison with previous verified solve on same snapshot
    previous = context.get("comparison_run")
    comparable = (
        previous
        and previous.get("registry_snapshot_id") == run.get("registry_snapshot_id")
        and previous.get("selected_institution_ids") == run.get("selected_institution_ids")
        and previous["result"].get("verified")
    )
    if comparable:
        ui.section("Previous vs current solve (same institution scope)", "Automatically captured when you re-solved with updated inputs.")
        names = {p["id"]: p["name"] for p in run["problem"]["projects"]}
        before, after = set(previous["result"]["selected"]), set(run["result"]["selected"])
        ui.kpis([
            {"label": "Previous score", "value": str(previous["result"]["points"]), "unit": "pts", "tone": "#64748B"},
            {"label": "Current score", "value": str(run["result"]["points"]), "unit": f"({run['result']['points'] - previous['result']['points']:+d})", "tone": "#0F766E"},
            {"label": "Added projects", "value": str(len(after - before)), "note": ", ".join(names[k] for k in sorted(after - before)) or "None", "tone": "#166534"},
            {"label": "Removed projects", "value": str(len(before - after)), "note": ", ".join(names[k] for k in sorted(before - after)) or "None", "tone": "#B42318"},
        ])

    # Part 2: Interactive What-If Scenario Sandbox (clones inputs without modifying saved baseline)
    ui.section(
        "Interactive what-if scenario sandbox",
        "Clone the reference budget & needs to test how changing total budget, rural safe seats (e.g. 700 → 1,050), or rules reshapes the portfolio — without overwriting your active plan.",
    )
    base_inputs = run["inputs"]
    base_budget = run["problem"]["budget"]
    with st.form("ec_e3_sandbox"):
        c1, c2, c3, c4 = st.columns(4)
        sim_total = c1.number_input("What-if total budget (cr BDT)", 10.0, 2000.0, value=float(base_budget["total"] / 10_000_000), step=5.0)
        sim_seats = c2.number_input("What-if rural safe seats", 0, 5000, value=int(base_inputs.get("rural_seats") or 700), step=50)
        sim_pfloor = c3.number_input("Primary min floor (cr)", 0.0, 100.0, value=float(run["problem"]["floors"]["primary"] / 10_000_000), step=1.0)
        sim_rep = c4.checkbox("Force lab replacement (A14)", value="A14" in run.get("force", ()))
        run_sim = st.form_submit_button("Run what-if scenario →", type="primary")

    if run_sim:
        base_ref = run_scenario()
        mod_inputs = {**base_ref["inputs"], "rural_seats": int(sim_seats)}
        floors = {k: v / 10_000_000 for k, v in base_ref["problem"]["floors"].items()}
        floors["primary"] = sim_pfloor
        sim_run = run_scenario(
            local_inputs=mod_inputs,
            total_crore=sim_total,
            floors=floors,
            force=("A14",) if sim_rep else (),
        )
        st.session_state["ec_whatif_pair"] = (base_ref, sim_run)

    if pair := st.session_state.get("ec_whatif_pair"):
        base_ref, sim_run = pair
        br, sr = base_ref["result"], sim_run["result"]
        if not sr.get("verified") or sr["selected"] is None:
            ui.callout(f"What-if scenario is not feasible (status: {sr['status']}). Protected salary was not cut.", kind="err")
            return
        ui.kpis([
            {"label": "Baseline allocated", "value": f"{br['spent'] / 10_000_000:,.2f} cr", "note": f"Unallocated: {br['unallocated'] / 10_000_000:,.2f} cr · {br['points']} pts", "tone": "#64748B"},
            {"label": "What-if allocated", "value": f"{sr['spent'] / 10_000_000:,.2f} cr", "note": f"Unallocated: {sr['unallocated'] / 10_000_000:,.2f} cr · {sr['points']} pts", "tone": "#0F766E"},
            {"label": "Allocation delta", "value": f"{(sr['spent'] - br['spent']) / 10_000_000:+,.2f} cr", "note": "Protected salary stayed fixed at 55.00 cr", "tone": "#2563EB"},
            {"label": "Unallocated delta", "value": f"{(sr['unallocated'] - br['unallocated']) / 10_000_000:+,.2f} cr", "tone": "#D97706"},
        ])

        fig_cmp = go.Figure()
        lvl_names = [ui.LEVEL_LABEL[l] for l in LEVELS]
        fig_cmp.add_trace(go.Bar(name="Baseline (reference)", x=lvl_names, y=[br["by_level"][l] / 10_000_000 for l in LEVELS], marker_color="#94A3B8"))
        fig_cmp.add_trace(go.Bar(name="What-if scenario", x=lvl_names, y=[sr["by_level"][l] / 10_000_000 for l in LEVELS], marker_color=ui.PRIMARY))
        fig_cmp.update_layout(barmode="group", yaxis_title="Crore BDT", xaxis_title=None)
        ui.chart_card(
            fig_cmp,
            key="ec-e3-whatif-lvl",
            title="Baseline vs What-If funding by education level",
            subtitle="Example: raising rural safe seats from 700 to 1,050 closes the verified seat gap and shifts primary expansion funds.",
            source="Live CP-SAT scenario re-solve (reference BDT crore fixture)",
            height=330,
        )
        pnames = {p["id"]: p["name"] for p in sim_run["problem"]["projects"]}
        b_set, s_set = set(br["selected"]), set(sr["selected"])
        st.markdown("**Added in What-If:** " + (", ".join(pnames[k] for k in sorted(s_set - b_set)) or "None"))
        st.markdown("**Removed in What-If:** " + (", ".join(pnames[k] for k in sorted(b_set - s_set)) or "None"))


def _render_limits(run, cur, context):
    result = run["result"]
    missing_n = len(run.get("missing_evidence") or [])
    ui.kpis([
        {"label": "Scenario data status", "value": "Self-reported" if run.get("scenario_origin") == "USER_ENTERED" else "Simulated", "tone": "#7C3AED"},
        {"label": "Missing evidence", "value": str(missing_n), "unit": "items", "note": "Blocked projects stay unfunded", "tone": "#D97706" if missing_n else "#166534"},
        {"label": "Solver status", "value": result["status"], "tone": "#0F766E"},
        {"label": "Independent verifier", "value": "PASSED ✓" if result.get("verified") else "FAILED", "note": f"{len(result.get('violations') or [])} violations", "tone": "#166534" if result.get("verified") else "#B42318"},
    ])

    ui.section("Five essential boundaries before using any recommendation")
    boundaries = [
        ("National evidence ≠ local need", "Historical country indicators in Global Insights raise questions to investigate; they never prove a particular school needs construction or grants."),
        ("Descriptive benchmark ≠ causal effect", "The historical LCG OLS benchmark and Ridge enrolment backtest describe past associations; they do not predict the causal return of a budget change."),
        ("Policy score ≠ learning gain", "The 30-point rubric records stated policy priorities (need, equity, resource use, readiness, evidence), not measured or predicted learning outcomes."),
        ("Modelled cost avoidance ≠ realized saving", "SDG 12 circular reuse compares equal-service material costs under stated assumptions; realized procurement savings require post-implementation auditing."),
        ("Scenario plan ≠ spending approval", "EduMesh AI supports human decision-making and auditability. Legal disbursement requires authorized officers, verified local records and governed approvals."),
    ]
    for idx in range(0, len(boundaries), 2):
        cols = st.columns(2, gap="medium")
        for col, (title, body) in zip(cols, boundaries[idx : idx + 2]):
            with col:
                with ui.card(f"e4-bound-{idx}-{title[:6]}"):
                    ui.card_title(title)
                    st.markdown(f'<div class="em-small">{body}</div>', unsafe_allow_html=True)

    with ui.card("e4-provenance"):
        ui.card_title("Input provenance & technical manifest", "Traceability record attached to this exact solve.")
        prov = run.get("input_provenance") or {}
        st.dataframe(
            [{"Parameter": k.replace("_", " ").title(), "Origin / Status": v} for k, v in prov.items()],
            hide_index=True,
            width="stretch",
        )
        st.caption(
            f"Registry snapshot: `{run.get('registry_snapshot_id', '—')}` · Input hash: `{result['input_hash']}` · "
            f"Solver: `{result.get('solver', 'CP-SAT')}` (seed `{result.get('solver_seed', 42)}`)"
        )


def render(services, context):
    if not plan_ready(context):
        ui.page_header("Explain & Compare", "Understand every choice and test alternatives", "Generate a validated recommendation first to inspect score breakdowns, counterfactuals and scenarios.")
        render_missing_plan_state(services, context, "Explain & Compare")
        return

    run = services.active_run()
    cur = ui.currency_code(context, run)
    u_lbl = ui.unit_label(context)

    if run["result"]["selected"] is None or not run["result"].get("verified"):
        ui.page_header("Explain & Compare", "Understand every choice and test alternatives")
        ui.callout("A feasible, verified allocation is required for trade-off explanations. Adjust your budget or constraints in Local Planning.", kind="warn")
        return

    ui.page_header(
        "Explain & Compare",
        "Understand every choice and test alternatives",
        f"Inspecting: {run.get('option_label', 'Recommended plan')} · {run['result']['points']} policy points · {ui.money(run['result']['spent'], currency=cur, context=context)} allocated.",
        badges=[ui.status_badge(run.get("scenario_origin", "DEMO")), ui.status_badge("OPTIMIZER")],
    )

    active = subnav("explain_compare", SUBTABS)
    if active == "ec_why":
        _render_why(run, cur, context)
    elif active == "ec_whynot":
        _render_whynot(services, run, cur, context)
    elif active == "ec_scenarios":
        _render_scenarios(run, cur, u_lbl, context)
    else:
        _render_limits(run, cur, context)
