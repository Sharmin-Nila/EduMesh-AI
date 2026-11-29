"""Single-page officer input flow for the active global Streamlit application."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re

import pandas as pd
import streamlit as st

from app import ui
from app.components.header import navigate
from app.demo.portfolio_registry import demo_registry
from app.views.global_ui import local_planning as lp
from app.views.intelligence import registry as registry_view
from edumesh import global_data as gd
from edumesh.demo import BASE, CAPS_CRORE, FLOORS_CRORE
from edumesh.registry_planning import PROJECT_ROLES
from edumesh.reuse import cost_resource_bundle


def _change(draft, key, value, context):
    if draft.get(key) != value:
        draft[key] = value
        context["plan_stale"] = True


def _amount(label, crore, context, **kwargs):
    shown = ui.display_from_crore(crore, context)
    value = st.number_input(label, min_value=0.0, value=float(shown), step=1.0,
                            format="%.2f", **kwargs)
    return ui.crore_from_display(value, context)


def _setup(services, draft, context):
    ui.section("1 · Plan details", "Choose a sample or enter your own scope. All planning inputs remain on this page.")
    modes = {"demo": "Guided fictional example", "own": "My institutions and budget"}
    mode = st.radio("Planning source", list(modes), index=0 if draft["source_mode"] == "demo" else 1,
                    format_func=modes.get, horizontal=True)
    if mode != draft["source_mode"]:
        if mode == "demo":
            services.reset_demo_registry()
            registry_view.load_draft(demo_registry())
            context["registry_draft_changed"] = False
            st.session_state.pop("plan_draft", None)
            st.rerun()
        draft["source_mode"] = "own"
        draft["selected_ids"] = []
        draft["floors"] = {level: 0.0 for level in FLOORS_CRORE}
        draft["caps"] = {"higher": draft["budget"]["total"]}
        draft["assumptions_reviewed"] = False
        draft["costs_reviewed"] = False
        draft["custom_projects"] = []
        context["plan_stale"] = True
        context["scenario_origin"] = "USER_ENTERED"
        st.rerun()

    has_manual = bool(st.session_state.get("manual_registry_records", {}).get("institutions"))
    a, b = st.columns(2)
    name = a.text_input("Plan name", value=draft["plan_name"])
    year = b.text_input("Fiscal year (YYYY-YY)", value=draft["fiscal_year"],
                        disabled=mode == "own" and has_manual)
    _change(draft, "plan_name", name.strip(), context)
    _change(draft, "fiscal_year", year.strip(), context)

    country_table = gd.countries()
    country_map = dict(zip(country_table["country_code"], country_table["country"]))
    codes = list(country_map)
    a, b, c = st.columns(3)
    country = a.selectbox("Country or territory", codes,
                          index=codes.index(draft["country_code"]) if draft["country_code"] in codes else 0,
                          format_func=lambda code: f"{country_map[code]} ({code})",
                          disabled=mode == "own" and has_manual)
    scope = b.selectbox("Planning scope", lp.SCOPES,
                        index=lp.SCOPES.index(draft["plan_scope"]) if draft["plan_scope"] in lp.SCOPES else 0)
    currencies = list(ui.CURRENCIES)
    currency = c.selectbox("Budget currency", currencies,
                           index=currencies.index(draft["currency"]) if draft["currency"] in currencies else 0,
                           format_func=ui.CURRENCIES.get, disabled=mode == "own" and has_manual)
    a, b = st.columns(2)
    units = list(ui.UNITS)
    unit = a.selectbox("Amount scale", units,
                       index=units.index(draft["display_units"]) if draft["display_units"] in units else 0,
                       format_func=lambda key: ui.UNITS[key][2])
    authority = b.text_input("Funding authority or note (optional)", value=draft["authority_note"])
    for key, value in (("country_code", country), ("plan_scope", scope), ("currency", currency),
                       ("display_units", unit), ("authority_note", authority.strip())):
        _change(draft, key, value, context)
    context.update(plan_name=draft["plan_name"], plan_scope=scope, country=country,
                   currency=currency, display_units=unit, authority_note=authority.strip())
    st.session_state["em_display_unit"] = unit
    if mode == "demo":
        st.caption("SIMULATED reference: six fictional institutions. Amounts and project costs are examples, not live funding data.")
    else:
        st.caption("Self-reported inputs are unverified. One currency per plan; changing currency does not convert values.")
    return mode


def _budget(draft, context, salary_minor, salary_known):
    currency = draft["currency"]
    unit = ui.UNITS[draft["display_units"]][1]
    ui.section("2 · Budget", "Enter the funding envelope. Institution salaries are protected automatically.")
    b = draft["budget"]
    a, col = st.columns(2)
    with a:
        total = _amount(f"Total budget · {currency} ({unit})", b["total"], context)
        protected = _amount(f"Other protected costs · {currency} ({unit})", b["protected"], context,
                            help="Mandatory costs other than salary or existing commitments.")
    with col:
        commitments = _amount(f"Existing commitments · {currency} ({unit})", b["commitments"], context)
        reserve = _amount(f"Emergency reserve · {currency} ({unit})", b["reserve"], context)
    new_budget = dict(total=total, protected=protected, commitments=commitments, reserve=reserve)
    _change(draft, "budget", new_budget, context)
    room = total - salary_minor / lp.CRORE - protected - commitments - reserve
    ui.kpis([
        {"label": "Protected salary", "value": ui.money(salary_minor, currency=currency, context=context)
         if salary_known else "Add an institution", "tone": "#64748B"},
        {"label": "Available for projects", "value": ui.money(max(0, round(room * lp.CRORE)),
                                                              currency=currency, context=context)
         if salary_known else "Pending salary", "tone": "#0F766E" if room >= 0 else "#B42318"},
    ])
    if salary_known:
        ui.plot(lp._waterfall_fig(ui.display_from_crore(total, context),
                                  ui.to_display(salary_minor, context),
                                  ui.display_from_crore(protected, context),
                                  ui.display_from_crore(commitments, context),
                                  ui.display_from_crore(reserve, context), currency, unit),
                key="one_page_budget_waterfall", height=260)
    if room < 0 and salary_known:
        st.error("Protected salary, costs, commitments, and reserve exceed the total budget. Increase the budget or revise the input records.")
    return room


def _institutions(services, snapshot, draft, context):
    ui.section("3 · Institutions", "Choose the institutions that this budget serves. Their salary and safe capacity affect the result.")
    if draft["source_mode"] == "own":
        manual_tab, advanced_tab = st.tabs(("Add institutions", "Upload or edit records"))
        with manual_tab:
            lp._manual_institution_entry(services, draft, context, one_page=True)
        with advanced_tab:
            registry_view.render(services, context)
        records = st.session_state.get("manual_registry_records", {})
        if not records.get("institutions"):
            st.info("Add at least one institution above. It will be validated automatically before planning.")
            return [], None
        if context.get("registry_draft_changed"):
            st.warning("Validate any edits made in the advanced registry before generating a new plan.")
        snapshot = services.ensure_demo_registry()
        return draft["selected_ids"], snapshot

    rows = snapshot["records"]["institutions"]
    names = {row["institution_id"]: f"{row['name']} · {row['education_level'].title()}" for row in rows}
    selected = st.multiselect("Institutions in this plan", list(names),
                              default=[pid for pid in draft["selected_ids"] if pid in names],
                              format_func=names.get, key=f"single_scope_{snapshot['snapshot_id']}")
    _change(draft, "selected_ids", selected, context)
    if selected:
        shown = [row for row in rows if row["institution_id"] in selected]
        st.dataframe([{"Institution": row["name"], "Level": row["education_level"].title(),
                       "Demand": row["school_age_demand"] if row["school_age_demand"] is not None else "UNKNOWN",
                       "Safe seats": row["capacity"], "Salary": ui.money(row["locked_salary"],
                                                                            currency=draft["currency"], context=context)}
                      for row in shown], hide_index=True, width="stretch")
        with st.expander("Inspect or edit the sample registry"):
            registry_view.render(services, context)
    else:
        st.warning("Select at least one institution.")
    return selected, snapshot


def _needs(snapshot, draft, context, selected):
    ui.section("4 · Needs and delivery", "Recorded seat gaps come from institutions. Review the additional learning and delivery assumptions below.")
    rows = [row for row in snapshot["records"]["institutions"] if row["institution_id"] in selected]
    roles = {row.get("planning_role") for row in rows}
    gaps = sum(max(0, row["school_age_demand"] - row["capacity"]) for row in rows
               if row["school_age_demand"] is not None)
    unknown = sum(row["school_age_demand"] is None for row in rows)
    ui.kpis([{"label": "Recorded seat gap", "value": f"{gaps:,}", "unit": "seats", "tone": "#2563EB"},
             {"label": "Unknown demand", "value": str(unknown), "unit": "institutions", "tone": "#D97706"}])
    current = draft["supplemental"]
    values = dict(current)
    if roles & {"rural_primary", "urban_primary"}:
        values["primary_proficiency"] = st.number_input("Primary learners meeting foundational expectations · %",
                                                         0, 100, int(current["primary_proficiency"]))
    if "secondary" in roles:
        values["retention_pct"] = st.number_input("Secondary students staying through the year · %",
                                                   0, 100, int(current["retention_pct"]))
        a, b = st.columns(2)
        values["secondary_practical"] = (
            a.number_input("Secondary practical hours delivered", min_value=0, value=int(current["secondary_practical"][0])),
            b.number_input("Secondary practical hours scheduled", min_value=1, value=int(current["secondary_practical"][1])))
        values["sustainability_gap"] = st.checkbox("Sustainability learning materials are needed (SDG 12)",
                                                    value=bool(current["sustainability_gap"]))
    if "college" in roles:
        values["college_lab_access_gap"] = st.checkbox("College lab access is insufficient",
                                                        value=bool(current["college_lab_access_gap"]))
        a, b = st.columns(2)
        values["college_practical"] = (
            a.number_input("College practical hours delivered", min_value=0, value=int(current["college_practical"][0])),
            b.number_input("College practical hours scheduled", min_value=1, value=int(current["college_practical"][1])))
    if "tvet" in roles:
        a, b = st.columns(2)
        values["tvet_practical"] = (
            a.number_input("TVET practical hours delivered", min_value=0, value=int(current["tvet_practical"][0])),
            b.number_input("TVET practical hours scheduled", min_value=1, value=int(current["tvet_practical"][1])))
    if "higher" in roles:
        a, b = st.columns(2)
        values["research_ready"] = a.checkbox("University research grants can be delivered", value=bool(current["research_ready"]))
        values["industry_partner_ready"] = b.checkbox("Industry research partner is ready", value=bool(current["industry_partner_ready"]))
        a, b = st.columns(2)
        values["industry_joint"] = (
            a.number_input("Joint industry research projects", min_value=0, value=int(current["industry_joint"][0])),
            b.number_input("Total active research projects", min_value=1, value=int(current["industry_joint"][1])))
    _change(draft, "supplemental", values, context)
    reviewed = st.checkbox("I reviewed the need and delivery assumptions for this plan",
                           value=bool(draft.get("assumptions_reviewed", draft["source_mode"] == "demo")))
    _change(draft, "assumptions_reviewed", reviewed, context)
    if draft["source_mode"] == "own":
        st.caption("Values prefilled from the fictional example are assumptions until you replace them with local evidence.")
    return all(pair[0] <= pair[1] for pair in
               (values["secondary_practical"], values["college_practical"],
                values["tvet_practical"], values["industry_joint"]))


def _projects_and_rules(services, snapshot, draft, context, selected):
    ui.section("5 · Projects and rules", "Review candidate costs and any local ideas, then generate the recommendation.")
    if draft["source_mode"] == "own":
        with st.expander("Add a local investment idea", expanded=not draft.get("custom_projects")):
            lp._custom_projects_panel(draft, snapshot, context)

    baseline = services.current_plan("baseline")
    original = {row["id"]: row["cost"] for row in baseline["problem"]["projects"]}
    chosen = set(selected)
    institutions = {row["institution_id"]: row for row in snapshot["records"]["institutions"]
                    if row["institution_id"] in chosen}
    roles = {row.get("planning_role") for row in institutions.values()}
    stock = sum(row["transferable_quantity"] for row in snapshot["records"].get("assets", [])
                if row["institution_id"] in chosen and row["asset_type"] == "reader"
                and row["safe"] and row["compatible"])
    original["A11"] = cost_resource_bundle(demand=400, transferable=stock,
                                            transfer_cost_bdt=200, new_cost_bdt=1000,
                                            other_cost_bdt=9_600_000)["total_project_cost_bdt"]
    local = []
    for project in draft.get("custom_projects", []):
        if project["institution_id"] in institutions:
            original[project["id"]] = project["cost"]
            local.append({"id": project["id"], "name": project["name"],
                          "level": institutions[project["institution_id"]]["education_level"]})
    factor = ui.UNITS[draft["display_units"]][0]
    label = f"Cost ({draft['currency']} {ui.UNITS[draft['display_units']][1]})"
    rows = [{"ID": row["id"], "Project": row["name"],
             "Level": ui.LEVEL_LABEL.get(row["level"], row["level"].title()),
             label: round(draft["cost_overrides"].get(row["id"], original[row["id"]] / lp.CRORE)
                          * lp.CRORE / factor, 2)}
            for row in [*baseline["problem"]["projects"], *local]
            if row["id"] not in PROJECT_ROLES or roles.intersection(PROJECT_ROLES[row["id"]])]
    catalogue = pd.DataFrame(rows)
    if catalogue.empty:
        st.warning("No candidate projects match these institution types. Add a local investment idea.")
        edited = catalogue
    else:
        edited = st.data_editor(catalogue, hide_index=True, num_rows="fixed", width="stretch",
                                disabled=["ID", "Project", "Level"],
                                column_config={label: st.column_config.NumberColumn(label, min_value=0.01,
                                                                                      step=0.01, format="%.2f")})
        try:
            preview_costs = {row["ID"]: Decimal(str(row[label])) * factor
                             for row in edited.to_dict("records")}
            if all(value.is_finite() and value > 0 and value == value.to_integral_value()
                   for value in preview_costs.values()):
                _change(draft, "cost_overrides", {
                    pid: int(value) / lp.CRORE for pid, value in preview_costs.items()
                    if int(value) != original[pid]}, context)
        except (InvalidOperation, TypeError, ValueError):
            pass
    st.caption("Example project costs are illustrative. Replace them with locally reviewed estimates for a real plan.")
    with st.expander("Advanced funding rules"):
        floors = {}
        for level in ("primary", "secondary", "college", "tvet", "higher"):
            floors[level] = _amount(f"{level.title()} minimum · {draft['currency']}",
                                    draft["floors"][level], context)
        higher_cap = _amount(f"Higher education maximum · {draft['currency']}",
                             draft["caps"]["higher"], context)
        replacement = st.checkbox("Require secondary lab replacement instead of repair",
                                  value=bool(draft["force_replacement"]))
    _change(draft, "floors", floors, context)
    _change(draft, "caps", {"higher": higher_cap}, context)
    _change(draft, "force_replacement", replacement, context)
    costs_reviewed = st.checkbox("I reviewed candidate project costs and funding rules",
                                 value=bool(draft.get("costs_reviewed", draft["source_mode"] == "demo")))
    _change(draft, "costs_reviewed", costs_reviewed, context)

    salary = lp._salary_minor(snapshot, selected)
    budget = draft["budget"]
    room = budget["total"] - salary / lp.CRORE - budget["protected"] - budget["commitments"] - budget["reserve"]
    ui.kpis([{"label": "Selected institutions", "value": str(len(selected)), "tone": "#2563EB"},
             {"label": "Protected salary", "value": ui.money(salary, currency=draft["currency"], context=context),
              "tone": "#64748B"},
             {"label": "Flexible project funds", "value": ui.money(round(room * lp.CRORE),
                                                                        currency=draft["currency"], context=context),
              "tone": "#0F766E" if room >= 0 else "#B42318"}])
    if not st.button("Generate recommendation →", type="primary", disabled=catalogue.empty,
                     use_container_width=True):
        return
    if not re.fullmatch(r"(\d{4})-(\d{2})", draft["fiscal_year"]) or (
        int(draft["fiscal_year"][:4]) + 1) % 100 != int(draft["fiscal_year"][-2:]):
        st.error("Enter a consecutive fiscal year, such as 2026-27.")
        return
    if not draft["plan_name"] or not selected:
        st.error("Enter a plan name and select or add at least one institution.")
        return
    if context.get("registry_draft_changed"):
        st.error("Validate the edited institution registry before generating a new plan.")
        return
    if room < 0:
        st.error("Protected costs exceed the total budget. Correct the budget or institution payroll.")
        return
    if not draft["assumptions_reviewed"] or not costs_reviewed:
        st.error("Confirm both the need assumptions and candidate costs before generating a recommendation.")
        return
    if not draft["needs_valid"]:
        st.error("Delivered practical hours and joint projects cannot exceed the scheduled or total counts.")
        return
    if higher_cap < floors["higher"]:
        st.error("Higher education maximum must be at least its minimum.")
        return
    costs = {}
    for row in edited.to_dict("records"):
        try:
            amount = Decimal(str(row[label])) * factor
            if not amount.is_finite() or amount <= 0 or amount != amount.to_integral_value():
                raise ValueError
            costs[row["ID"]] = int(amount)
        except (InvalidOperation, ValueError, TypeError):
            st.error(f"{row['ID']}: enter a positive project cost.")
            return
    draft["cost_overrides"] = {pid: value / lp.CRORE for pid, value in costs.items()
                               if value != original[pid]}
    changes = {pid: {"cost": value} for pid, value in costs.items() if value != original[pid]}
    with st.spinner("Checking budget rules and finding the best eligible portfolio..."):
        try:
            services.solve_registry_plan(
                selected_ids=selected, total_crore=budget["total"],
                protected_crore=budget["protected"], commitments_crore=budget["commitments"],
                reserve_crore=budget["reserve"], supplemental_inputs=draft["supplemental"],
                floors=floors, caps=draft["caps"], project_overrides=changes,
                force_replacement=replacement, custom_projects=draft.get("custom_projects", []))
        except ValueError as error:
            st.error(f"The plan cannot be generated with these inputs: {error}")
            return
    navigate(context, "recommendation", subtab="rec_summary")
    st.rerun()


def render(services, context):
    services.ensure_demo_registry()
    if context.pop("wizard_reset_required", False):
        st.session_state.pop("plan_draft", None)
    if context.pop("registry_editor_refresh_required", False):
        registry_view.load_draft(demo_registry())
        context["registry_draft_changed"] = False
    current_records = st.session_state.get("registry_current")
    if current_records is not None and context.get("validated_records") is not None \
            and current_records != context["validated_records"]:
        context["registry_draft_changed"] = True
        context["plan_stale"] = True
    snapshot, draft = lp._ensure_draft(services, context)
    if draft["source_mode"] == "demo" and not draft.get("one_page_demo_initialized"):
        draft["assumptions_reviewed"] = True
        draft["costs_reviewed"] = True
        draft["one_page_demo_initialized"] = True
    ui.page_header("Local Planning", "One-page budget planner",
                   "Enter the plan, budget, institutions, needs and project costs below. Generate a verified recommendation when ready.",
                   badges=[ui.status_badge("USER_ENTERED" if draft["source_mode"] == "own" else "DEMO")])
    _setup(services, draft, context)
    snapshot = services.ensure_demo_registry()
    selected = st.session_state.get(f"single_scope_{snapshot['snapshot_id']}", draft["selected_ids"]) \
        if draft["source_mode"] == "demo" else [
        row["institution_id"] for row in st.session_state.get("manual_registry_records", {}).get("institutions", [])]
    salary = lp._salary_minor(snapshot, selected) if draft["source_mode"] == "demo" else sum(
        int(row["locked_salary"]) for row in st.session_state.get("manual_registry_records", {}).get("institutions", []))
    _budget(draft, context, salary, draft["source_mode"] == "demo" or bool(selected))
    selected, snapshot = _institutions(services, snapshot, draft, context)
    if not selected or snapshot is None:
        st.info("Add or select an institution to unlock needs and project review on this same page.")
        return
    draft["needs_valid"] = _needs(snapshot, draft, context, selected)
    _projects_and_rules(services, snapshot, draft, context, selected)
