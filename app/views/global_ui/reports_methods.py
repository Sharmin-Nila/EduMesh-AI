"""F1–F4 · Reports & Methods: Review & Export, 35-Metric Library, Models & Methods, Data Sources."""

from __future__ import annotations

import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import ui
from app.components.header import navigate, subnav
from app.plan_presentation import budget_distribution, level_distribution, selected_projects
from app.views.global_ui.recommendation import plan_ready, render_missing_plan_state
from edumesh import global_data as gd
from edumesh.data import data_inventory
from edumesh.diagnose import fit_lcg

SUBTABS = [
    ("rm_export", "Review & Export"),
    ("rm_metrics", "Metric Library (35)"),
    ("rm_models", "Models & Methods"),
    ("rm_sources", "Data Sources"),
]


def _markdown_report(run: dict, cur: str, context: dict) -> str:
    result = run["result"]
    lines = budget_distribution(run)
    levels = level_distribution(run)
    projects = selected_projects(run)
    origin = "Self-reported scenario" if run.get("scenario_origin") == "USER_ENTERED" else "Guided fictional V4 reference case"
    rows = [
        f"# EduMesh AI · {context.get('plan_name', 'Budget Plan Summary')}",
        "",
        f"- **Scope & origin:** {origin} · Country `{run['problem'].get('country_code', context.get('country', '—'))}` · FY `{run['problem'].get('fiscal_year', '—')}` · Currency `{cur}`",
        f"- **Chosen option:** {run.get('option_label', 'Recommended plan')} (`{run.get('option_id', result['input_hash'][:12])}`)",
        f"- **Registry snapshot:** `{run.get('registry_snapshot_id', '—')}`",
        f"- **Input hash:** `{result['input_hash']}`",
        f"- **Solver & verifier:** {result['status']} · Independent verifier: {'PASSED' if result['verified'] else 'FAILED'}",
        f"- **Selected institutions:** {', '.join(run.get('selected_institution_ids', []))}",
        "",
        "## Complete budget accounting",
        "",
        f"| Budget line | Amount ({cur} {ui.unit_label(context)}) | Share of total |",
        "| --- | ---: | ---: |",
    ]
    for line in lines:
        rows.append(f"| {line['Item']} | {ui.money(line['BDT'], currency=None, context=context)} | {line['Share of total (%)']:.2f}% |")
    rows.append(f"| **Total budget** | **{ui.money(run['problem']['budget']['total'], currency=None, context=context)}** | **100.00%** |")
    rows.extend(["", "## Project funding by education level", "", f"| Education level | Projects | Amount ({cur} {ui.unit_label(context)}) |", "| --- | ---: | ---: |"])
    for lvl in levels:
        amt_minor = int(round(lvl["Crore BDT"] * 10_000_000))
        rows.append(f"| {lvl['Education level']} | {lvl['Projects']} | {ui.money(amt_minor, currency=None, context=context)} |")
    rows.extend(["", "## Funded projects", "", f"| ID | Project | Level | Cost ({cur} {ui.unit_label(context)}) | Policy points |", "| --- | --- | --- | ---: | ---: |"])
    for p in projects:
        amt_minor = int(round(p["Crore BDT"] * 10_000_000))
        rows.append(f"| {p['ID']} | {p['Project']} | {p['Level']} | {ui.money(amt_minor, currency=None, context=context)} | {p['Policy points']} |")
    rows.extend([
        "",
        f"**Total policy points:** {result['points']} (transparent priority rubric, not predicted learning gain).",
        "",
        "> **Governance boundary:** This document records a scenario allocation for human scrutiny. It does not authorize expenditure or establish causal learning impact.",
    ])
    return "\n".join(rows) + "\n"


def _render_export(services, context):
    if not plan_ready(context):
        render_missing_plan_state(services, context, "Review & Export")
        return

    run = services.active_run()
    result = run["result"]
    cur = ui.currency_code(context, run)
    history = services.review_history()

    if not result.get("verified") or result["selected"] is None:
        ui.callout("A feasible, verified allocation is required before recording a review or exporting.", kind="err")
        return

    ui.kpis([
        {"label": "Plan status", "value": result["status"], "note": run.get("option_label", "Recommended plan"), "tone": "#0F766E"},
        {"label": "Independent verifier", "value": "PASSED ✓", "note": "All hard rules verified", "tone": "#166534"},
        {"label": "Human reviews", "value": str(len(history)), "note": "Session-isolated demo log", "tone": "#2563EB"},
        {"label": "Run version", "value": result["input_hash"][:10], "note": f"Snapshot {run.get('registry_snapshot_id', '—')}", "tone": "#64748B"},
    ])

    md_report = _markdown_report(run, cur, context)
    proj_df = pd.DataFrame(selected_projects(run))
    audit_json = json.dumps(
        {
            "plan_name": context.get("plan_name", "Education plan"),
            "option_label": run.get("option_label", "Recommended plan"),
            "registry_snapshot_id": run.get("registry_snapshot_id"),
            "currency": cur,
            "fiscal_year": run["problem"].get("fiscal_year"),
            "budget": run["problem"]["budget"],
            "result": result,
            "selected_projects": [p for p in run["problem"]["projects"] if p["id"] in set(result["selected"])],
        },
        indent=2,
        default=str,
    )

    left, right = st.columns([1.25, 1.0], gap="medium")
    with left:
        with ui.card("rm-export-downloads"):
            ui.card_title("Download exact scenario reports", "Exports always reflect the currently selected option and exact verified accounting.")
            d1, d2, d3 = st.columns(3)
            d1.download_button("One-page report (.md)", md_report, file_name="edumesh-budget-report.md", mime="text/markdown", use_container_width=True, key="rm_dl_md")
            d2.download_button("Funded projects (.csv)", proj_df.to_csv(index=False), file_name="edumesh-funded-projects.csv", mime="text/csv", use_container_width=True, key="rm_dl_csv")
            d3.download_button("Audit bundle (.json)", audit_json, file_name="edumesh-audit-bundle.json", mime="application/json", use_container_width=True, key="rm_dl_json")
            with st.expander("Preview executive summary", expanded=True):
                st.markdown(md_report)

    with right:
        with ui.card("rm-review-form"):
            ui.card_title("Record human review", "Documents scrutiny of this exact run. Does not legally authorize disbursement.")
            with st.form("rm_human_review"):
                reviewer = st.text_input("Reviewer label (demo only; avoid personal PII)", placeholder="Example: Finance Committee Officer")
                decision = st.selectbox("Review status", ("Accept for further review", "Flag for revision", "Reject scenario"))
                reason = st.text_area("Review rationale", placeholder="Summarize what you checked (budget lines, constraints, evidence gaps)...")
                save_btn = st.form_submit_button("Record human review", type="primary", use_container_width=True)
            if save_btn:
                full_reason = f"[{decision}] {reason.strip()}" if reason.strip() else ""
                try:
                    receipt = services.record_review(context.get("planning_preview_scenario", "custom"), reviewer, full_reason)
                except ValueError as err:
                    st.error(str(err))
                else:
                    st.success(f"Human review recorded for input `{receipt['input_hash'][:12]}` (reproduction check passed).")
                    st.rerun()

            st.caption("Public demo reviews are stored in a temporary database isolated to your browser session.")

        with ui.card("rm-history"):
            ui.card_title("Session decision history", "Append-only audit log for this session.")
            history = services.review_history()
            if history:
                st.dataframe(
                    [
                        {
                            "Time (UTC)": r["timestamp_utc"],
                            "Reviewer": r["reviewer"],
                            "Reason": r["reason"],
                            "Input": r["input_hash"][:12],
                            "Points": r["points"],
                        }
                        for r in history
                    ],
                    hide_index=True,
                    width="stretch",
                )
            else:
                st.info("No human reviews recorded yet in this session.")

    # SDG 12 Plan vs Observed Monitoring
    with ui.card("rm-monitoring"):
        ui.card_title("SDG 12 plan vs observed actuals", "Observed post-implementation spending and outcomes are tracked separately once collected.")
        bundle = run["resource_bundle"]
        selected = set(result["selected"])
        if "A11" in selected:
            st.dataframe(
                [
                    {"Measure": "Reusable readers supplied", "Planned": f"{bundle['transferred'] + bundle['purchased']:,} of {bundle['demand']:,}", "Observed": "Awaiting implementation"},
                    {"Measure": "Units transferred from surplus", "Planned": f"{bundle['transferred']:,}", "Observed": "Awaiting implementation"},
                    {"Measure": "Material cost", "Planned": f"{cur} {bundle['material_cost_bdt']:,}", "Observed": "Awaiting audited actuals"},
                ],
                hide_index=True,
                width="stretch",
            )
        else:
            st.caption("Reusable reader project A11 is not selected in this option.")


def _render_metrics(services, context):
    library = services.metric_library()["metrics"]

    # Contextual values from active snapshot if available
    live_vals = {}
    if snap_id := context.get("snapshot_id"):
        try:
            diag = services.diagnose(snap_id)
            for m in diag.get("metrics", []):
                live_vals[m["metric_id"]] = (m.get("value"), m.get("unit"), m.get("data_status"))
        except Exception:
            pass

    f1, f2 = st.columns([2.2, 1.0])
    query = f1.text_input("Search all 35 V4 metrics by ID, plain name, or formula", placeholder="Example: IUR, learning loss, LCL, CRUR, RIR", key="rm_m_q").strip().lower()
    units = ["All units", *sorted({m["unit"] for m in library})]
    u_pick = f2.selectbox("Unit", units, key="rm_m_unit")

    shown = [
        m for m in library
        if (u_pick == "All units" or m["unit"] == u_pick)
        and (not query or query in f"{m['metric_id']} {m['name']} {m['formula']} {m['limitations']}".lower())
    ]

    ui.callout(
        f"Showing {len(shown)} of {len(library)} canonical V4 metric definitions. Every zero or invalid denominator returns UNKNOWN — never 0.",
        kind="info",
    )

    if "learning loss" in query or "lcl" in query:
        ui.callout("Note on LCL (Learning adjustment loss): LCL measures the percentage gap between expected years and learning-adjusted years — it is NOT a financial expenditure loss.", kind="warn")

    for i in range(0, len(shown), 2):
        cols = st.columns(2, gap="medium")
        for col, m in zip(cols, shown[i : i + 2]):
            with col:
                with ui.card(f"rm-metric-{m['metric_id']}"):
                    live = live_vals.get(m["metric_id"])
                    live_badge = (
                        ui.badge(f"Active scope: {live[0]} {live[1]}", "optimizer")
                        if live and live[0] is not None
                        else ui.badge("Context / formula", "neutral")
                    )
                    ui.html(
                        f'<div class="em-project-head"><div class="em-project-name">{m["metric_id"]} · {m["name"]}</div>'
                        f'{live_badge}</div>'
                        f'<div class="em-small" style="margin:.35rem 0"><b>Formula:</b> <code>{m["formula"]}</code> · <b>Unit:</b> {m["unit"]}</div>'
                        f'<div class="em-small"><b>Limitation:</b> {m["limitations"]}</div>'
                    )

    lib_df = pd.DataFrame(shown)
    st.download_button(
        "Download full 35-metric dictionary CSV",
        lib_df.to_csv(index=False),
        file_name="edumesh-v4-metric-library.csv",
        mime="text/csv",
        key="rm_metrics_csv",
    )


def _render_models(services):
    models = services.model_results()
    forecast = models["forecast"]
    robustness = models["robustness"]
    lcg_summary, lcg_df = fit_lcg()

    t1, t2, t3, t4 = st.tabs(("Historical LCG Benchmark", "Enrolment Forecast Backtest", "CP-SAT Optimization", "Data-Dependent Models"))

    with t1:
        ui.kpis([
            {"label": "Sample cohort", "value": str(lcg_summary["sample"]), "unit": "countries", "tone": "#0F766E"},
            {"label": "In-sample R²", "value": f"{lcg_summary['r_squared']:.3f}", "tone": "#2563EB"},
            {"label": "5-fold held-out R²", "value": f"{lcg_summary['held_out_r_squared']:.3f}", "note": f"Held-out MAE: {lcg_summary['held_out_mae_years']:.2f} yrs", "tone": "#7C3AED"},
            {"label": "Countries ≤ −1 yr", "value": str(lcg_summary["below_minus_one_year"]), "note": "Descriptive screening only", "tone": "#D97706"},
        ])
        st.dataframe(robustness["variants"], hide_index=True, width="stretch")
        ui.callout(lcg_summary["limitations"], kind="note", title="Interpretation boundary")

    with t2:
        err_df = pd.DataFrame(forecast["errors"])
        fig = go.Figure(
            go.Bar(
                x=err_df["model"],
                y=err_df["mae_pp"],
                marker_color=[ui.PRIMARY, "#94A3B8", "#CBD5E1"],
                text=[f"{v:.2f} pp" for v in err_df["mae_pp"]],
                textposition="outside",
            )
        )
        fig.update_layout(yaxis_title="Mean Absolute Error (percentage points)", xaxis_title=None)
        ui.chart_card(
            fig,
            key="rm-forecast-mae",
            title="Historical secondary enrolment forecast — chronological backtest (2015–2019)",
            subtitle=f"Evaluated on {forecast['test_rows']} test country-year observations across {forecast['test_countries']} countries.",
            source="Supplied gender enrolment extract (chronological holdout)",
            meaning="Lower MAE is better. Because observations end in 2019–2020, this validates the historical pipeline — it does NOT issue a current 2026 forecast.",
            height=320,
            table=err_df,
        )

    with t3:
        with ui.card("rm-cpsat"):
            ui.card_title("Why CP-SAT optimization does not require ML training", "Exact constrained integer optimization with independent verification.")
            st.markdown(
                "- **Objective:** Maximize total 30-point policy priority score across eligible projects; on a proven optimum, break ties by minimizing total project spend.\n"
                "- **Hard constraints (never softened):** Protected payroll, other protected costs, commitments, emergency reserve, mandatory safety defects, level minimum floors, level caps, prerequisites (`any_of`), mutual-exclusion conflicts (`A04` vs `A14`), transferable stock limits, and fund envelopes.\n"
                "- **Independent verifier (`edumesh/optimizer.py:verify_solution`):** Independently re-checks every budget line, constraint, and integer total before any plan can be displayed or reviewed."
            )

    with t4:
        ui.callout(
            "Honest unavailability: EduMesh refuses to display fabricated fitted charts for models whose required multi-year verified panels are not yet present in public data.",
            kind="warn",
            title="Data-dependent research models",
        )
        st.dataframe(
            [
                {"Model": "Budget-to-learning causal panel regression", "Status": "UNAVAILABLE", "Required data": "Comparable multi-year audited education expenditure linked to standardized learning assessments"},
                {"Model": "Infrastructure diminishing returns curve", "Status": "UNAVAILABLE", "Required data": "Institution-level longitudinal seat expansion and attendance/outcome records"},
                {"Model": "University research productivity (RIE) model", "Status": "UNAVAILABLE", "Required data": "Lagged inflation-adjusted university R&D spend with verified publication/patent quality panel"},
                {"Model": "Peer efficiency frontier (DEA)", "Status": "UNAVAILABLE", "Required data": "Comparable verified institution input-output panel with audited costs"},
            ],
            hide_index=True,
            width="stretch",
        )


def _render_sources():
    inv = data_inventory()
    cov = gd.coverage_summary()
    ui.kpis([
        {"label": "Challenge extracts", "value": str(len(inv["source_rows"])), "unit": "CSV files", "note": f"{inv['nonmissing_observations']:,} nonmissing rows", "tone": "#0F766E"},
        {"label": "World Bank WDI", "value": str(inv["wdi_series_available"]), "unit": "series", "note": "217 countries · 2010–2025", "tone": "#2563EB"},
        {"label": "World Bank HCI+", "value": "4", "unit": "series", "note": "2010, 2015, 2020, 2025 panel", "tone": "#7C3AED"},
        {"label": "Total map observations", "value": f"{cov['observations']:,}", "note": "Missing values stay missing", "tone": "#64748B"},
    ])

    source_rows = [
        {"Source": "Supplied challenge · basic_edu_share.csv", "Domain": "Access (long-run)", "Status": "Loaded (Public)", "Coverage": f"{inv['source_rows']['basic_edu_share.csv']:,} rows", "Origin": "Our World in Data / UIS"},
        {"Source": "Supplied challenge · gender_edu_gap.csv", "Domain": "Enrolment & gender equity", "Status": "Loaded (Public)", "Coverage": f"{inv['source_rows']['gender_edu_gap.csv']:,} rows", "Origin": "Our World in Data / UIS"},
        {"Source": "Supplied challenge · learning_adjusted_years.csv", "Domain": "Learning (LAYS)", "Status": "Loaded (Public)", "Coverage": f"{inv['source_rows']['learning_adjusted_years.csv']:,} rows", "Origin": "World Bank / OWID"},
        {"Source": "Supplied challenge · out_of_school_children.csv", "Domain": "Out-of-school children", "Status": "Loaded (Public)", "Coverage": f"{inv['source_rows']['out_of_school_children.csv']:,} rows", "Origin": "UIS / OWID"},
        {"Source": "World Bank WDI API extract (37 indicators)", "Domain": "Access, finance, teachers, skills, R&D, context", "Status": "Loaded (Public)", "Coverage": "217 countries · 2010–2025", "Origin": "https://data.worldbank.org"},
        {"Source": "World Bank Human Capital Index+ panel", "Domain": "Human capital (HCI+, EYS, HLO, LAYS)", "Status": "Loaded (Public)", "Coverage": "218 economies · 2010–2025", "Origin": "https://www.worldbank.org/en/publication/human-capital"},
        {"Source": "Institution registry, facilities, assets & research", "Domain": "Local planning & SDG 12", "Status": "Guided fictional sample OR user-entered", "Coverage": "Session-isolated", "Origin": "Local Planning Step 3"},
        {"Source": "Audited institution budget execution (BER/BSC)", "Domain": "Public finance monitoring", "Status": "Locally required", "Coverage": "Not in public extract", "Origin": "Requires ministry/district finance ledger"},
    ]
    src_df = pd.DataFrame(source_rows)
    with ui.card("rm-src-table"):
        ui.card_title("Authoritative source register", "Every public source loaded by EduMesh AI plus locally required records.")
        st.dataframe(src_df, hide_index=True, width="stretch")
        st.download_button(
            "Download source register CSV",
            src_df.to_csv(index=False),
            file_name="edumesh-source-register.csv",
            mime="text/csv",
            key="rm_src_csv",
        )


def render(services, context):
    ui.page_header(
        "Reports & Methods",
        "Export auditable plans, record review & inspect every formula",
        "All 35 V4 metric definitions, historical model checks, source provenance, and human-review exports live here.",
        badges=[ui.badge("35 V4 metrics", "historical"), ui.badge("Transparent methodology", "neutral")],
    )
    active = subnav("reports_methods", SUBTABS)
    if active == "rm_export":
        _render_export(services, context)
    elif active == "rm_metrics":
        _render_metrics(services, context)
    elif active == "rm_models":
        _render_models(services)
    else:
        _render_sources()
