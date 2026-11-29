"""The ten audience-facing EduMesh pages, with technical detail disclosed in place."""

import json

import pandas as pd
import streamlit as st

from app import guided, plan_wizard, world_view
from app.demo.portfolio_registry import demo_registry
from app.views.intelligence import budget_history, diagnosis, efficiency, overview, registry, research_skills
from app.views.planning import approval_impact, resources
from edumesh.data import data_inventory
from edumesh.demo import BASE


def _navigate(context, page):
    context["navigate_to"] = page


def _ready(context):
    run = context.get("custom_scenario")
    return bool(run and run.get("registry_snapshot_id") == context.get("snapshot_id")
                and not context.get("registry_draft_changed") and not context.get("plan_stale"))


def _need_plan(context):
    st.warning("Generate a current recommendation from a validated institution snapshot first.")
    st.button("Plan a budget →", type="primary", on_click=_navigate,
              args=(context, "Plan a Budget"))


def home(services, context):
    guided.start(services, context)
    st.caption("SDG 12: the planning process checks compatible reuse, repair and sharing before counting new purchases as the only option.")


def education(services, context):
    st.header("Education Intelligence")
    st.write("Use historical national patterns to decide what needs closer local investigation.")
    a, b = st.columns(2)
    profiles = [services.country_profile(code) for code in ("BGD", "NER")]
    for column, profile in zip((a, b), profiles):
        values = {metric["metric_id"]: metric["value"] for metric in profile["metrics"]}
        with column, st.container(border=True):
            st.subheader(profile["name"])
            st.metric("Learning-adjusted years · 2020", f"{values['LAYS']:.2f}")
            st.metric("Learning gap against benchmark", f"{values['LCG']:+.2f} years")
            st.caption("Historical source extract + fitted mixed-year benchmark; no causal or budget claim.")
    st.info("Different country signals call for different questions. They do not prove which local building or project to fund.")
    world_tab, global_tab, compare_tab = st.tabs(("Interactive globe", "Global evidence", "Country comparison and model checks"))
    with world_tab:
        st.subheader("Where are learning years lower?")
        world_view.render_globe(services)
        world_view.render_comparison(services, key="education_country_comparison")
    with global_tab:
        overview.render(services, context)
    with compare_tab:
        diagnosis.render(services, context)


def institution(services, context):
    snapshot = services.ensure_demo_registry()
    if context.pop("registry_editor_refresh_required", False):
        registry.load_draft(demo_registry())
        context["registry_draft_changed"] = False
    if "registry_current" not in st.session_state and context.get("validated_records"):
        registry.load_draft(context.get("validated_records") or demo_registry())
        context["registry_draft_changed"] = False
    st.header("Institution Intelligence")
    st.write("Inspect local demand, safe capacity and existing facilities before considering new spending.")
    if backup := context.get("legacy_registry_backup"):
        st.warning("A previous session used an older registry format. Its records are available below; review the planning roles and validate them before planning.")
        st.download_button("Download previous registry records", json.dumps(backup, indent=2, default=str),
                           file_name="edumesh-previous-registry.json", mime="application/json")
        if st.button("Restore previous records for editing"):
            registry.load_draft(backup)
            context["registry_draft_changed"] = True
            context["plan_stale"] = True
            st.rerun()
    if st.button("Reload complete simulated demo registry"):
        snapshot = services.reset_demo_registry()
        registry.load_draft(demo_registry())
        context["registry_draft_changed"] = False
        st.rerun()
    st.caption(f"{snapshot['data_mode']} · {snapshot['snapshot_id']} · {snapshot['observation_period']}")
    count, salary, unknown = st.columns(3)
    count.metric("Institutions", len(snapshot["records"]["institutions"]))
    salary.metric("Recorded annual salary", f"{snapshot['payroll_bdt'] / 10_000_000:,.2f} cr")
    unknown.metric("Unknown demand", sum(row["school_age_demand"] is None
                                         for row in snapshot["records"]["institutions"]))
    needs_tab, editor_tab, metrics_tab = st.tabs(("Needs and facilities", "Edit or upload registry", "Efficiency metrics"))
    with needs_tab:
        st.dataframe([
            {"Institution": row["name"], "Level": row["education_level"].title(),
             "Demand": row["demand"], "Safe seats": row["safe_seats"],
             "Seat shortage": row["shortage"], "Status": row["flag"]}
            for row in snapshot["capacity"]], hide_index=True, width="stretch")
        st.caption("A missing demand is UNKNOWN. Capacity shortages require inspection and alternative review before construction.")
    with editor_tab:
        registry.render(services, context)
    with metrics_tab:
        efficiency.render(services, context)


def investment(services, context):
    services.ensure_demo_registry()
    st.header("Investment Intelligence")
    st.write("Separate budget evidence, practical delivery and university research from school learning outcomes.")
    budget_tab, practical_tab, research_tab = st.tabs(("Budget history", "Practical education", "Research and industry"))
    with budget_tab:
        budget_history.render(services, context)
    with practical_tab:
        run = context.get("custom_scenario") if _ready(context) else None
        inputs = run["inputs"] if run else BASE
        st.caption("SIMULATED officer input · not measured in the sample registry" if run else
                   "SIMULATED reference assumption · not measured in the sample registry")
        rows = [
            {"Education level": "Secondary", "Delivered": inputs["secondary_practical"][0],
             "Scheduled": inputs["secondary_practical"][1]},
            {"Education level": "College", "Delivered": inputs["college_practical"][0],
             "Scheduled": inputs["college_practical"][1]},
            {"Education level": "TVET", "Delivered": inputs["tvet_practical"][0],
             "Scheduled": inputs["tvet_practical"][1]},
        ]
        st.bar_chart(pd.DataFrame(rows), x="Education level", y=["Delivered", "Scheduled"])
        st.dataframe([{**row, "Delivery rate (%)": round(100 * row["Delivered"] / row["Scheduled"], 1)}
                      for row in rows], hide_index=True, width="stretch")
        st.caption("Delivered hours and scheduled hours must refer to the same subject and period before use in a real plan.")
    with research_tab:
        research_skills.render(services, context)


def plan(services, context):
    plan_wizard.render(services, context)


def allocation(services, context):
    if not _ready(context):
        _need_plan(context)
        return
    guided.distribution(services, context)


def resource(services, context):
    if not _ready(context):
        _need_plan(context)
        return
    run = services.active_run()
    if not run["result"].get("verified"):
        st.warning("No verified portfolio is available for resource comparison. Adjust the planning rules.")
        return
    st.header("Resource Optimization")
    st.write("Compare equal-service reuse and purchase before treating new procurement as the only option.")
    resources.render(services, context)
    selected = set(run["result"].get("selected") or ())
    st.subheader("Repair and sharing in this portfolio")
    st.dataframe([
        {"Option": row["name"], "Cost · cr": row["cost"] / 10_000_000,
         "Decision": "Selected" if row["id"] in selected else "Not selected",
         "Evidence": row["reason"]}
        for row in run["problem"]["projects"] if row["id"] in ("A04", "A07", "A11")
    ], hide_index=True, width="stretch")
    st.caption("Material cost avoided is modelled at equal service. It is not an observed saving or a learning outcome.")


def explain(services, context):
    if not _ready(context):
        _need_plan(context)
        return
    guided.explain(services, context)
    st.subheader("Compare the wider education context")
    st.write("Country data helps identify broad access, learning and equity patterns. The budget recommendation itself comes from your institution records, project costs and funding rules; the national data does not prove a local project will improve learning.")
    world_view.render_comparison(services, key="result_country_comparison")
    with st.expander("Evidence, scoring rules and constraints"):
        run = services.active_run()
        st.write(f"Registry snapshot: {run['registry_snapshot_id']}")
        st.write(f"Input hash: {run['result']['input_hash']}")
        st.write("The 30-point rubric scores need, equity, resource use, readiness and evidence. It is a policy preference, not a predicted outcome.")
        if run["missing_evidence"]:
            st.warning("Needs verification: " + "; ".join(run["missing_evidence"]))


def review(services, context):
    if not _ready(context):
        _need_plan(context)
        return
    st.header("Review & Reports")
    if not services.active_run()["result"].get("verified"):
        st.warning("A feasible verified allocation is required before review.")
        return
    st.write("Download the exact scenario plan and record a human review of its input version.")
    run = services.active_run()
    st.info(f"Chosen option: {run.get('option_label', 'Recommended plan')}. The report below uses this exact portfolio.")
    st.download_button(
        "Download complete budget report",
        guided._brief(run, guided.budget_distribution(run),
                      guided.level_distribution(run), guided.selected_projects(run)),
        file_name="edumesh-budget-report.md", mime="text/markdown",
    )
    approval_impact.render(services, context)


def methods(services, context):
    st.header("Data & Methodology")
    st.write("Definitions, sources and validation stay available without interrupting the planning journey.")
    metrics_tab, models_tab, sources_tab = st.tabs(("35 metric definitions", "Historical model checks", "Data sources"))
    with metrics_tab:
        library = services.metric_library()["metrics"]
        query = st.text_input("Search metrics by ID, name or formula").strip().lower()
        shown = [row for row in library if query in
                 f"{row['metric_id']} {row['name']} {row['formula']}".lower()]
        st.caption(f"Showing {len(shown)} of {len(library)} definitions. Missing local inputs are UNKNOWN, never zero.")
        st.dataframe(pd.DataFrame([
            {"ID": row["metric_id"], "Metric": row["name"], "Unit": row["unit"],
             "Formula": row["formula"], "Limitation": row["limitations"]}
            for row in shown]), hide_index=True, width="stretch")
    with models_tab:
        result = services.model_results()
        forecast = result["forecast"]
        st.subheader("Secondary enrolment forecast · historical backtest")
        st.dataframe(forecast["errors"], hide_index=True, width="stretch")
        st.caption(f"{forecast['test_rows']} test rows, {forecast['test_countries']} countries, 2015–2019. Old observations do not support a current forecast.")
        st.subheader("Learning gap benchmark robustness")
        st.dataframe(result["robustness"]["variants"], hide_index=True, width="stretch")
        st.info("Budget-to-learning, infrastructure returns, research productivity and peer efficiency remain unavailable without comparable verified panels.")
    with sources_tab:
        inventory = data_inventory()
        st.dataframe([
            {"Dataset": name, "Source rows": count, "Status": "Historical challenge extract"}
            for name, count in inventory["source_rows"].items()
        ], hide_index=True, width="stretch")
        st.caption(f"{inventory['nonmissing_observations']:,} nonmissing normalized observations; missing values remain missing. WDI availability does not by itself qualify a causal or budget-outcome model.")
        st.caption("Complete V4 proposal and build guide are local reference documents. Public demo inputs are synthetic.")


PAGES = {
    "Home": home,
    "Education Intelligence": education,
    "Institution Intelligence": institution,
    "Investment Intelligence": investment,
    "Plan a Budget": plan,
    "Recommended Allocation": allocation,
    "Resource Optimization": resource,
    "Explain & Compare": explain,
    "Review & Reports": review,
    "Data & Methodology": methods,
}
