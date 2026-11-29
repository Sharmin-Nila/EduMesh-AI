"""C1–C5 · Five-step Local Planning Wizard bound directly to the validated registry and CP-SAT engine."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import ui
from app.components.header import navigate
from app.demo.portfolio_registry import demo_registry
from app.views.intelligence import registry as registry_view
from edumesh import global_data as gd
from edumesh.demo import BASE, CAPS_CRORE, FLOORS_CRORE
from edumesh.registry_planning import PROJECT_ROLES
from edumesh.reuse import cost_resource_bundle

CRORE = 10_000_000
STEPS = ["Setup", "Budget", "Institutions", "Needs", "Review & Rules"]
SUPPLEMENTAL_KEYS = {
    "primary_proficiency", "secondary_practical", "retention_pct",
    "college_lab_access_gap", "college_practical", "tvet_practical",
    "research_ready", "industry_partner_ready", "industry_joint", "sustainability_gap",
}
SCOPES = ("District / Municipality", "Single Institution", "Region / Province", "National", "NGO / Programme")
ROLES = {
    "Rural primary school": ("rural_primary", "primary", "school"),
    "Urban primary school": ("urban_primary", "primary", "school"),
    "Secondary school": ("secondary", "secondary", "school"),
    "College": ("college", "college", "college"),
    "Technical or vocational institute": ("tvet", "tvet", "institute"),
    "University": ("higher", "higher", "university"),
}
IDEA_CATEGORIES = ("Safety", "More places", "Teaching", "Practical skills", "Research", "Sustainability", "Other")
URGENCY = {"Some need": 30, "Clear need": 60, "Urgent need": 100}
EQUITY = {"Broad benefit": 2, "Helps an underserved group": 4, "Strong equity priority": 6}
RESOURCE = {"Mostly new resources": 1, "Some existing resources": 3, "Uses existing resources well": 5}
READINESS = {"Not ready yet": 1, "Partly ready": 3, "Ready to start": 5}
EVIDENCE = {"Idea only": 1, "Records need review": 2, "Checked local records": 4}


def _empty_manual():
    return {"institutions": [], "facilities": [], "research": [], "assets": []}


def _ensure_draft(services, context):
    snapshot = services.ensure_demo_registry()
    if "registry_current" not in st.session_state and context.get("validated_records"):
        registry_view.load_draft(context.get("validated_records") or demo_registry())
        context["registry_draft_changed"] = False

    draft = st.session_state.get("plan_draft")
    required = {"budget", "selected_ids", "supplemental", "floors", "caps", "source_mode", "fiscal_year"}
    if not isinstance(draft, dict) or draft.get("snapshot_id") != snapshot["snapshot_id"] or not required.issubset(draft):
        is_own = context.get("scenario_origin") == "USER_ENTERED"
        first_inst = snapshot["records"]["institutions"][0]
        draft = {
            "snapshot_id": snapshot["snapshot_id"],
            "source_mode": "own" if is_own else "demo",
            "plan_name": context.get("plan_name") or ("My education plan" if is_own else "Guided reference example"),
            "plan_scope": context.get("plan_scope") or "District / Municipality",
            "country_code": context.get("country") or first_inst["country_code"],
            "currency": context.get("currency") or first_inst["currency"],
            "display_units": context.get("display_units") or ("million" if is_own else "crore"),
            "authority_note": context.get("authority_note", ""),
            "fiscal_year": first_inst["fiscal_year"],
            "budget": {"total": 100.0, "protected": 10.0, "commitments": 0.0, "reserve": 5.0},
            "selected_ids": [row["institution_id"] for row in snapshot["records"]["institutions"]],
            "supplemental": {key: BASE[key] for key in SUPPLEMENTAL_KEYS},
            "floors": dict(FLOORS_CRORE) if not is_own else {k: 0.0 for k in FLOORS_CRORE},
            "caps": dict(CAPS_CRORE) if not is_own else {"higher": 100.0},
            "force_replacement": False,
            "cost_overrides": {},
            "custom_projects": [],
            "assumptions_reviewed": False,
            "costs_reviewed": False,
        }
        st.session_state["plan_draft"] = draft
        st.session_state.setdefault("wizard_step", 0)
    else:
        draft.setdefault("plan_name", context.get("plan_name") or "Education budget plan")
        draft.setdefault("plan_scope", context.get("plan_scope") or "District / Municipality")
        draft.setdefault("country_code", context.get("country") or "BGD")
        draft.setdefault("currency", context.get("currency") or "BDT")
        draft.setdefault("display_units", context.get("display_units") or "crore")
        draft.setdefault("authority_note", "")
    return snapshot, draft


def _salary_minor(snapshot, selected_ids) -> int:
    chosen = set(selected_ids)
    return sum(row["locked_salary"] for row in snapshot["records"]["institutions"] if row["institution_id"] in chosen)


def _go_step(n: int):
    st.session_state["wizard_step"] = n


def _waterfall_fig(total_d, salary_d, protected_d, commitments_d, reserve_d, cur, unit_lbl):
    flexible = max(0.0, total_d - salary_d - protected_d - commitments_d - reserve_d)
    fig = go.Figure(
        go.Waterfall(
            x=["Total budget", "Protected salary", "Other protected", "Commitments", "Reserve", "Flexible funds"],
            measure=["absolute", "relative", "relative", "relative", "relative", "total"],
            y=[total_d, -salary_d, -protected_d, -commitments_d, -reserve_d, 0],
            text=[f"{v:,.2f}" for v in (total_d, salary_d, protected_d, commitments_d, reserve_d, flexible)],
            textposition="outside",
            connector=dict(line=dict(color="#CBD5E1")),
            increasing=dict(marker=dict(color="#12324A")),
            decreasing=dict(marker=dict(color="#64748B")),
            totals=dict(marker=dict(color=ui.PRIMARY)),
        )
    )
    fig.update_layout(yaxis_title=f"{cur} ({unit_lbl})", showlegend=False, margin=dict(l=8, r=8, t=22, b=8))
    return fig


def _capacity_bar_fig(rows):
    ordered = sorted(
        rows,
        key=lambda r: (max(0, (r["school_age_demand"] or 0) - r["capacity"]), r["name"]),
    )
    names = [r["name"] for r in ordered]
    demand = [r["school_age_demand"] if r["school_age_demand"] is not None else 0 for r in ordered]
    seats = [r["capacity"] for r in ordered]
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Verified demand", y=names, x=demand, orientation="h", marker_color="#94A3B8"))
    fig.add_trace(go.Bar(name="Safe functional seats", y=names, x=seats, orientation="h", marker_color=ui.PRIMARY))
    fig.update_layout(barmode="group", xaxis_title="Learners / places", yaxis_title=None)
    return fig


# --------------------------------------------------------------------------- C1 Setup
def _step_setup(services, snapshot, draft, context):
    ui.section("Step 1 · Planning Setup", "Choose whether to explore the guided fictional example or build a plan from your own institutions.")

    mode_options = {
        "demo": "Try a guided fictional example (6 institutions · instant start)",
        "own": "Create my own plan (enter institutions or upload records)",
    }
    current_mode = draft["source_mode"]
    chosen_mode = st.radio(
        "How would you like to start?",
        list(mode_options),
        index=0 if current_mode == "demo" else 1,
        format_func=mode_options.get,
        horizontal=True,
        key="lp_c1_mode",
    )

    if chosen_mode != current_mode:
        context["plan_stale"] = True
        if chosen_mode == "demo":
            services.reset_demo_registry()
            registry_view.load_draft(demo_registry())
            context["registry_draft_changed"] = False
            context["scenario_origin"] = "DEMO"
            context["currency"] = "BDT"
            context["display_units"] = "crore"
            context["country"] = "BGD"
            st.session_state.pop("plan_draft", None)
            st.session_state["wizard_step"] = 0
            st.rerun()
        else:
            draft["source_mode"] = "own"
            draft["plan_name"] = "My education budget plan"
            draft["selected_ids"] = []
            draft["floors"] = {lvl: 0.0 for lvl in FLOORS_CRORE}
            draft["caps"] = {"higher": draft["budget"]["total"]}
            draft["display_units"] = "million"
            draft["currency"] = "USD"
            context["currency"] = "USD"
            context["display_units"] = "million"
            context["scenario_origin"] = "USER_ENTERED"
            st.rerun()

    meta = gd.countries().sort_values("country")
    country_map = dict(zip(meta["country_code"], meta["country"]))
    has_manual_inst = bool(st.session_state.get("manual_registry_records", {}).get("institutions"))

    with st.form("lp_c1_form"):
        if chosen_mode == "demo":
            ui.callout(
                "The guided example uses 6 fictional institutions (Rural Primary, Urban Primary, Secondary, College, TVET, University) "
                "with a validated 100 crore BDT reference budget and 55 crore protected payroll. You can inspect or edit any step.",
                kind="info",
                title="Guided fictional reference fixture",
            )
            c1, c2 = st.columns(2)
            plan_name = c1.text_input("Plan title", value=draft["plan_name"])
            unit_choice = c2.selectbox(
                "Display unit (display scale only — stored amounts never change)",
                list(ui.UNITS),
                index=list(ui.UNITS).index(draft["display_units"]) if draft["display_units"] in ui.UNITS else 0,
                format_func=lambda k: ui.UNITS[k][2],
            )
            country = "BGD"
            currency = "BDT"
            fiscal_year = "2026-27"
            scope = "District / Municipality"
            authority_note = "Guided fictional scenario (no real funds)"
        else:
            c1, c2 = st.columns(2)
            plan_name = c1.text_input("Plan name", value=draft["plan_name"], placeholder="Example: Northern District FY 2027-28")
            fiscal_year = c2.text_input(
                "Planning fiscal year (YYYY-YY)",
                value=draft["fiscal_year"],
                disabled=has_manual_inst,
                help="Example: 2026-27 or 2027-28. Institutions added in Step 3 share this fiscal year.",
            )
            c1, c2 = st.columns(2)
            default_iso = draft["country_code"] if draft["country_code"] in country_map else "USA"
            country = c1.selectbox(
                "Country or territory",
                list(country_map),
                index=list(country_map).index(default_iso),
                format_func=lambda c: f"{country_map[c]} ({c})",
                disabled=has_manual_inst,
            )
            scope = c2.selectbox(
                "Planning scope",
                SCOPES,
                index=SCOPES.index(draft["plan_scope"]) if draft["plan_scope"] in SCOPES else 0,
            )
            c1, c2 = st.columns(2)
            cur_list = list(ui.CURRENCIES)
            cur_idx = cur_list.index(draft["currency"]) if draft["currency"] in cur_list else 1
            currency = c1.selectbox(
                "Budget currency (one currency per plan; no automatic FX conversion)",
                cur_list,
                index=cur_idx,
                format_func=ui.CURRENCIES.get,
                disabled=has_manual_inst,
            )
            unit_choice = c2.selectbox(
                "Display unit",
                list(ui.UNITS),
                index=list(ui.UNITS).index(draft["display_units"]) if draft["display_units"] in ui.UNITS else 1,
                format_func=lambda k: ui.UNITS[k][2],
            )
            authority_note = st.text_input(
                "Funding authority & scope note (optional)",
                value=draft.get("authority_note", ""),
                placeholder="Example: Draft district capital envelope pending committee review",
            )

        left_btn, right_btn = st.columns([1, 2])
        back_home = left_btn.form_submit_button("← Back to overview", use_container_width=True)
        cont = right_btn.form_submit_button("Continue to Budget Setup →", type="primary", use_container_width=True)

    if back_home:
        navigate(context, "overview")
        st.rerun()
    if cont:
        match = re.fullmatch(r"(\d{4})-(\d{2})", fiscal_year.strip())
        if not match or (int(match.group(1)) + 1) % 100 != int(match.group(2)):
            st.error("Enter a valid consecutive fiscal year such as 2026-27 or 2027-28.")
            return
        if not plan_name.strip():
            st.error("Enter a plan name before continuing.")
            return
        draft.update(
            plan_name=plan_name.strip(),
            plan_scope=scope,
            country_code=country,
            currency=currency,
            display_units=unit_choice,
            fiscal_year=fiscal_year.strip(),
            authority_note=authority_note.strip(),
        )
        context.update(
            plan_name=draft["plan_name"],
            plan_scope=scope,
            country=country,
            currency=currency,
            display_units=unit_choice,
            authority_note=authority_note.strip(),
        )
        st.session_state["em_display_unit"] = unit_choice
        st.session_state["wizard_step"] = 1
        st.rerun()


# --------------------------------------------------------------------------- C2 Budget
def _step_budget(services, snapshot, draft, context):
    cur = draft["currency"]
    u_lbl = ui.UNITS[draft["display_units"]][1]
    ui.section(
        "Step 2 · Budget Setup",
        f"Enter your total funding envelope in {cur} ({u_lbl}). Protected obligations and salaries are always deducted before allocating projects.",
    )

    salary_known = draft["source_mode"] == "demo" or bool(draft["selected_ids"])
    salary_bdt = _salary_minor(snapshot, draft["selected_ids"]) if salary_known else 0
    salary_d = ui.to_display(salary_bdt, context)

    left, right = st.columns([1.2, 1.0], gap="medium")
    with left:
        with st.form("lp_c2_budget"):
            b = draft["budget"]
            total_d = st.number_input(
                f"Total authorized / estimated budget · {cur} ({u_lbl})",
                min_value=0.0,
                value=ui.display_from_crore(b["total"], context),
                step=1.0,
                format="%.2f",
            )
            c1, c2 = st.columns(2)
            prot_d = c1.number_input(
                f"Other protected obligations · {cur} ({u_lbl})",
                min_value=0.0,
                value=ui.display_from_crore(b["protected"], context),
                step=1.0,
                format="%.2f",
                help="Mandatory operating expenses not already counted in salary or commitments.",
            )
            comm_d = c2.number_input(
                f"Existing commitments · {cur} ({u_lbl})",
                min_value=0.0,
                value=ui.display_from_crore(b["commitments"], context),
                step=1.0,
                format="%.2f",
                help="Multi-year signed obligations; do not double-count with protected costs.",
            )
            res_d = st.number_input(
                f"Emergency reserve · {cur} ({u_lbl})",
                min_value=0.0,
                value=ui.display_from_crore(b["reserve"], context),
                step=1.0,
                format="%.2f",
            )
            with st.expander("What counts as protected costs?"):
                st.caption(
                    "Staff payroll (automatically summed from Step 3 institution records), utilities, statutory grants, "
                    "existing signed contracts, and an emergency reserve are kept strictly outside the project optimizer."
                )

            b1, b2 = st.columns([1, 2])
            go_back = b1.form_submit_button("← Back to Setup", use_container_width=True)
            cont = b2.form_submit_button("Continue to Institutions →", type="primary", use_container_width=True)

    room_d = total_d - salary_d - prot_d - comm_d - res_d

    with right:
        with ui.card("lp-c2-summary"):
            ui.card_title("Funding summary", "Live accounting preview before optimization")
            ui.kpis([
                {"label": "Total budget", "value": f"{total_d:,.2f}", "unit": f"{cur} {u_lbl}", "tone": "#12324A"},
                {
                    "label": "Locked salary",
                    "value": f"{salary_d:,.2f}" if salary_known else "Pending",
                    "unit": f"{cur} {u_lbl}" if salary_known else "Step 3",
                    "tone": "#64748B",
                },
                {
                    "label": "Flexible funds" if salary_known else "Before salary deducted",
                    "value": f"{max(0.0, room_d):,.2f}",
                    "unit": f"{cur} {u_lbl}",
                    "note": "Available for eligible projects" if salary_known else "Not yet available — institution payroll added next",
                    "tone": "#0F766E" if room_d >= 0 else "#B42318",
                },
            ])
            if room_d < 0:
                ui.callout(
                    f"Protected costs exceed total budget by {-room_d:,.2f} {cur} {u_lbl}. Increase the budget or revise protected items; salary is never cut automatically.",
                    kind="err",
                    title="Protected budget shortfall",
                )
            elif salary_known:
                fig = _waterfall_fig(total_d, salary_d, prot_d, comm_d, res_d, cur, u_lbl)
                ui.plot(fig, key="lp_c2_waterfall", height=270)
            else:
                ui.callout(
                    "Provisional total only: institution payroll will be summed and locked in Step 3 before calculating flexible project funds.",
                    kind="info",
                )

    if go_back:
        _go_step(0)
        st.rerun()
    if cont:
        if room_d < 0:
            st.error(f"Protected costs exceed the total budget by {-room_d:,.2f} {cur} {u_lbl}. Correct the budget before continuing.")
            return
        draft["budget"] = {
            "total": ui.crore_from_display(total_d, context),
            "protected": ui.crore_from_display(prot_d, context),
            "commitments": ui.crore_from_display(comm_d, context),
            "reserve": ui.crore_from_display(res_d, context),
        }
        if draft["source_mode"] == "own":
            draft["caps"] = {"higher": max(draft["budget"]["total"], draft["caps"].get("higher", 0.0))}
        context["plan_stale"] = True
        _go_step(2)
        st.rerun()


# --------------------------------------------------------------------------- C3 Institutions
def _manual_institution_entry(services, draft, context, *, one_page=False):
    cur = draft["currency"]
    u_lbl = ui.UNITS[draft["display_units"]][1]
    factor = ui.UNITS[draft["display_units"]][0]
    records = st.session_state.setdefault("manual_registry_records", _empty_manual())

    ui.callout(
        "These are self-reported institution records. EduMesh validates every row, locks their combined payroll, and derives seat gaps directly from your entries.",
        kind="info",
        title="Self-reported institution scope",
    )

    if records["institutions"]:
        total_sal_minor = sum(int(r["locked_salary"]) for r in records["institutions"])
        total_dem = sum(int(r["school_age_demand"]) for r in records["institutions"] if r["school_age_demand"])
        total_cap = sum(int(r["capacity"]) for r in records["institutions"])
        gaps = sum(
            1 for r in records["institutions"]
            if r["school_age_demand"] and int(r["school_age_demand"]) > int(r["capacity"])
        )
        ui.kpis([
            {"label": "Institutions", "value": str(len(records["institutions"])), "tone": "#0F766E"},
            {"label": "Total demand", "value": f"{total_dem:,}", "tone": "#2563EB"},
            {"label": "Safe seats", "value": f"{total_cap:,}", "note": f"{gaps} with seat shortage", "tone": "#7C3AED"},
            {"label": "Locked payroll", "value": ui.money(total_sal_minor, currency=cur, context=context), "tone": "#64748B"},
        ])

        with ui.card("lp-c3-own-list"):
            ui.card_title(f"Your institutions ({len(records['institutions'])})")
            st.dataframe(
                [
                    {
                        "ID": r["institution_id"],
                        "Institution": r["name"],
                        "Type": r["planning_role"].replace("_", " ").title(),
                        "Area": r["district_code"],
                        "Demand": r["school_age_demand"] or "UNKNOWN",
                        "Safe seats": int(r["capacity"]),
                        f"Salary ({cur} {u_lbl})": round(int(r["locked_salary"]) / factor, 2),
                    }
                    for r in records["institutions"]
                ],
                hide_index=True,
                width="stretch",
            )
            ids = {f"{r['name']} ({r['institution_id']})": r["institution_id"] for r in records["institutions"]}
            r1, r2 = st.columns([3, 1])
            rem = r1.selectbox("Remove an institution", list(ids), label_visibility="collapsed", key="lp_c3_rem_sel")
            if r2.button("Remove selected", use_container_width=True, key="lp_c3_rem_btn"):
                pid = ids[rem]
                for tbl in records:
                    records[tbl] = [row for row in records[tbl] if row["institution_id"] != pid]
                draft["custom_projects"] = [p for p in draft.get("custom_projects", []) if p["institution_id"] != pid]
                if one_page:
                    if records["institutions"]:
                        _validate_manual_records(services, records, draft, context)
                    else:
                        draft["selected_ids"] = []
                        context["plan_stale"] = True
                st.rerun()

    # Add institution form
    with ui.card("lp-c3-add-inst"):
        ui.card_title("Add an institution", "Fields adapt automatically to the selected institution level.")
        role_label = st.selectbox("Institution type", list(ROLES), key="lp_c3_role")
        role, level, kind = ROLES[role_label]
        with st.form("lp_c3_add_form", clear_on_submit=True):
            a, b = st.columns(2)
            name = a.text_input("Institution name", placeholder="Example: North Valley Primary School")
            area = b.text_input("District or service area", placeholder="Example: North District")
            a, b, c = st.columns(3)
            enrol = a.number_input("Students enrolled", min_value=0, value=500, step=25)
            cap = b.number_input("Safe places available", min_value=0, value=450, step=25, help="Currently usable safe seats.")
            teachers = c.number_input("Teaching staff (FTE)", min_value=0.0, value=20.0, step=1.0)
            a, b, c = st.columns([1.2, 1.4, 1.4])
            demand_unk = a.checkbox("Demand unknown")
            demand = b.number_input("Learners needing a place", min_value=0, value=600, step=25)
            salary_d = c.number_input(f"Annual protected salary · {cur} ({u_lbl})", min_value=0.0, value=2.0, step=0.25, format="%.2f")

            safety = "Not checked"
            repair_lab = False
            repair_cost_d = 0.5
            avail_h, used_h, life_y, readers = 40, 10, 5, 0
            res_known = False
            res_act_d, res_tot_d = 1.0, 20.0

            with st.expander("Optional: buildings, labs, reusable stock, or research evidence"):
                if role == "rural_primary":
                    safety = st.selectbox("Building safety inspection", ("Not checked", "Checked: safe", "Checked: unsafe"))
                elif role == "secondary":
                    repair_lab = st.checkbox("An inspected teaching lab can be repaired")
                    x1, x2, x3 = st.columns(3)
                    repair_cost_d = x1.number_input(f"Lab repair cost ({cur} {u_lbl})", min_value=0.0, value=0.5, step=0.1, format="%.2f")
                    avail_h = x2.number_input("Lab hours available", min_value=0, value=40)
                    used_h = x3.number_input("Lab hours used", min_value=0, value=10)
                    y1, y2 = st.columns(2)
                    life_y = y1.number_input("Useful years after repair", min_value=0, value=5)
                    readers = y2.number_input("Safe compatible readers to share", min_value=0, value=0)
                elif role == "higher":
                    res_known = st.checkbox("University research expenditure records available")
                    x1, x2 = st.columns(2)
                    res_act_d = x1.number_input(f"Actual research spending ({cur} {u_lbl})", min_value=0.0, value=1.0, step=0.1)
                    res_tot_d = x2.number_input(f"Total university spending ({cur} {u_lbl})", min_value=0.0, value=20.0, step=1.0)
                else:
                    st.caption("No extra specialized inspection fields are required for this level.")

            added = st.form_submit_button("+ Add institution", type="primary")

        if added:
            if not name.strip() or not area.strip():
                st.error("Enter both an institution name and a district/service area.")
            elif repair_lab and (repair_cost_d <= 0 or life_y <= 0 or used_h > avail_h):
                st.error("For a repairable lab, enter positive cost & useful life, and used hours ≤ available hours.")
            elif res_known and (res_tot_d <= 0 or res_act_d > res_tot_d):
                st.error("Total university spending must be positive and ≥ actual research spending.")
            else:
                used_ids = {r["institution_id"] for r in records["institutions"]}
                idx = 1
                while f"USER-{idx:03d}" in used_ids:
                    idx += 1
                pid = f"USER-{idx:03d}"
                fy = draft["fiscal_year"]
                sal_minor = str(int((Decimal(str(salary_d)) * factor).to_integral_value()))
                records["institutions"].append({
                    "institution_id": pid, "name": name.strip(), "country_code": draft["country_code"],
                    "district_code": area.strip(), "education_level": level, "institution_type": kind,
                    "fiscal_year": fy, "enrolment": str(int(enrol)), "capacity": str(int(cap)),
                    "school_age_demand": "" if demand_unk else str(int(demand)),
                    "teacher_fte": str(teachers), "locked_salary": sal_minor,
                    "currency": cur, "verified_by": "self-report (unverified)",
                    "data_status": "USER_REPORTED", "planning_role": role,
                    "source_id": f"USER-ENTRY-{pid}",
                })
                if safety != "Not checked":
                    records["facilities"].append({
                        "facility_id": f"{pid}-ROOM", "institution_id": pid, "period": fy,
                        "facility_type": "classroom",
                        "safety_status": "unsafe" if safety == "Checked: unsafe" else "self_checked_safe",
                        "functional": "false" if safety == "Checked: unsafe" else "true",
                        "available_hours": "0", "used_hours": "0", "safe_seats": "0",
                        "repair_cost_bdt": "0", "remaining_life_years": "10",
                        "source_id": f"USER-ENTRY-{pid}",
                    })
                if role == "secondary" and repair_lab:
                    records["facilities"].append({
                        "facility_id": f"{pid}-LAB", "institution_id": pid, "period": fy,
                        "facility_type": "teaching_lab", "safety_status": "self_checked_repairable",
                        "functional": "true", "available_hours": str(int(avail_h)),
                        "used_hours": str(int(used_h)), "safe_seats": "0",
                        "repair_cost_bdt": str(int((Decimal(str(repair_cost_d)) * factor).to_integral_value())),
                        "remaining_life_years": str(int(life_y)), "source_id": f"USER-ENTRY-{pid}",
                    })
                if role == "secondary" and readers > 0:
                    records["assets"].append({
                        "asset_id": f"{pid}-READERS", "institution_id": pid, "period": fy,
                        "asset_type": "reader", "quantity": str(int(readers)),
                        "transferable_quantity": str(int(readers)), "safe": "true",
                        "compatible": "true", "source_id": f"USER-ENTRY-{pid}",
                    })
                if role == "higher" and res_known:
                    records["research"].append({
                        "institution_id": pid, "country_code": draft["country_code"], "year": fy[:4],
                        "fiscal_year": fy,
                        "research_budget": str(int((Decimal(str(res_act_d)) * factor).to_integral_value())),
                        "actual_research_spending": str(int((Decimal(str(res_act_d)) * factor).to_integral_value())),
                        "total_expenditure": str(int((Decimal(str(res_tot_d)) * factor).to_integral_value())),
                        "currency": cur, "researchers_fte": "0", "research_grants": "0",
                        "projects_completed": "0", "phd_students": "0", "industry_funded_rd": "0",
                        "source_url": f"USER-ENTRY-{pid}", "data_status": "USER_REPORTED",
                    })
                if one_page:
                    _validate_manual_records(services, records, draft, context)
                st.rerun()

    # Budget reconciliation check
    sal_minor = sum(int(r["locked_salary"]) for r in records["institutions"])
    b = draft["budget"]
    total_minor = int(Decimal(str(b["total"])) * CRORE)
    other_minor = int((Decimal(str(b["protected"])) + Decimal(str(b["commitments"])) + Decimal(str(b["reserve"]))) * CRORE)
    remaining_minor = total_minor - sal_minor - other_minor

    if records["institutions"]:
        if remaining_minor < 0:
            ui.callout(
                f"Your institutions add {ui.money(sal_minor, currency=cur, context=context)} of protected payroll, "
                f"exceeding the remaining budget by {ui.money(-remaining_minor, currency=cur, context=context)}. Go back to Step 2 to raise the budget or revise payroll.",
                kind="err",
                title="Payroll exceeds budget",
            )
        else:
            ui.callout(
                f"Locked payroll: {ui.money(sal_minor, currency=cur, context=context)} · "
                f"Flexible project funding remaining: {ui.money(remaining_minor, currency=cur, context=context)}.",
                kind="ok",
                title="Budget & payroll reconciled",
            )

    if one_page:
        if st.button("Validate institution records", disabled=not records["institutions"] or remaining_minor < 0):
            if _validate_manual_records(services, records, draft, context):
                st.rerun()
        return

    b1, b2 = st.columns([1, 2])
    if b1.button("← Back to Budget", use_container_width=True, key="lp_c3_own_back"):
        _go_step(1)
        st.rerun()
    if b2.button(
        "Validate & continue to Needs →",
        type="primary",
        use_container_width=True,
        disabled=not records["institutions"] or remaining_minor < 0,
        key="lp_c3_own_next",
    ):
        if _validate_manual_records(services, records, draft, context):
            _go_step(3)
            st.rerun()


def _validate_manual_records(services, records, draft, context):
    result = services.validate_registry(records)
    if result["status"] != "VALID":
        st.error("Please fix the institution validation errors below.")
        st.dataframe(result["errors"], hide_index=True, width="stretch")
        return False
    context["snapshot_id"] = result["snapshot_id"]
    context["scenario_origin"] = "USER_ENTERED"
    context["demo_registry_loaded"] = False
    registry_view.load_draft(records)
    context["registry_draft_changed"] = False
    draft["snapshot_id"] = result["snapshot_id"]
    draft["selected_ids"] = [row["institution_id"] for row in records["institutions"]]
    draft["floors"] = {lvl: 0.0 for lvl in FLOORS_CRORE}
    draft["caps"] = {"higher": max(0.0, draft["budget"]["total"])}
    context["plan_stale"] = True
    return True


def _step_institutions(services, snapshot, draft, context):
    ui.section("Step 3 · Institution Scope", "Select or enter the institutions served by this budget. Their payroll and safe seats feed the optimizer directly.")

    if draft["source_mode"] == "own":
        tab_manual, tab_csv = st.tabs(("Add institutions manually", "Upload CSV / Advanced table editor"))
        with tab_manual:
            _manual_institution_entry(services, draft, context)
        with tab_csv:
            st.caption("Download templates, upload CSV tables, edit rows, and validate directly against the strict schema.")
            registry_view.render(services, context)
        return

    # Demo mode institution scope
    cur = draft["currency"]
    u_lbl = ui.UNITS[draft["display_units"]][1]
    factor = ui.UNITS[draft["display_units"]][0]
    rows = snapshot["records"]["institutions"]
    names = {r["institution_id"]: f"{r['name']} · {r['education_level'].title()}" for r in rows}

    selected = st.multiselect(
        "Institutions included in this funding scope",
        list(names),
        default=[pid for pid in draft["selected_ids"] if pid in names],
        format_func=names.get,
        key=f"lp_c3_sel_{snapshot['snapshot_id']}",
    )
    chosen = set(selected)
    shown = [r for r in rows if r["institution_id"] in chosen]

    total_dem = sum(r["school_age_demand"] for r in shown if r["school_age_demand"] is not None)
    total_cap = sum(r["capacity"] for r in shown)
    gap_count = sum(1 for r in shown if r["school_age_demand"] is not None and r["school_age_demand"] > r["capacity"])
    sal_minor = _salary_minor(snapshot, selected)

    ui.kpis([
        {"label": "Selected institutions", "value": f"{len(shown)} / {len(rows)}", "tone": "#0F766E"},
        {"label": "Verified demand", "value": f"{total_dem:,}", "unit": "learners", "tone": "#2563EB"},
        {"label": "Safe seats", "value": f"{total_cap:,}", "note": f"{gap_count} institution(s) with seat shortage", "tone": "#7C3AED"},
        {"label": "Locked payroll", "value": ui.money(sal_minor, currency=cur, context=context), "tone": "#64748B"},
    ])

    if shown:
        left, right = st.columns([1.45, 1.0], gap="medium")
        with left:
            fig = _capacity_bar_fig(shown)
            ui.chart_card(
                fig,
                key="lp-c3-cap-chart",
                title="Where do safe seats fall short of demand?",
                subtitle="Ordered by seat shortage. Missing demand stays UNKNOWN.",
                source=f"Validated snapshot {snapshot['snapshot_id']} (simulated sample)",
                height=310,
            )
        with right:
            with ui.card("lp-c3-scope-box"):
                ui.card_title("Selected institution records", "Salaries and seat gaps feed directly into optimization.")
                st.dataframe(
                    [
                        {
                            "Institution": r["name"],
                            "Level": r["education_level"].title(),
                            "Demand": r["school_age_demand"] if r["school_age_demand"] is not None else "UNKNOWN",
                            "Safe seats": r["capacity"],
                            "Gap": max(0, r["school_age_demand"] - r["capacity"]) if r["school_age_demand"] is not None else "UNKNOWN",
                            f"Salary ({u_lbl})": round(r["locked_salary"] / factor, 2),
                        }
                        for r in shown
                    ],
                    hide_index=True,
                    width="stretch",
                )
    else:
        ui.callout("Select at least one institution to continue.", kind="warn")

    with st.expander("Advanced: edit sample tables or upload CSV records"):
        registry_view.render(services, context)

    b1, b2 = st.columns([1, 2])
    if b1.button("← Back to Budget", use_container_width=True, key="lp_c3_back"):
        _go_step(1)
        st.rerun()
    if b2.button("Continue to Needs Assessment →", type="primary", use_container_width=True, disabled=not selected, key="lp_c3_next"):
        draft["selected_ids"] = selected
        context["plan_stale"] = True
        _go_step(3)
        st.rerun()


# --------------------------------------------------------------------------- C4 Needs Assessment
def _step_needs(services, snapshot, draft, context):
    ui.section("Step 4 · Needs Assessment", "Review verified local gaps from your institution records and confirm delivery assumptions.")

    selected = set(draft["selected_ids"])
    insts = [r for r in snapshot["records"]["institutions"] if r["institution_id"] in selected]
    roles = {r.get("planning_role") for r in insts}
    facilities = [r for r in snapshot["records"]["facilities"] if r["institution_id"] in selected]
    assets = [r for r in snapshot["records"].get("assets", []) if r["institution_id"] in selected]
    research = [r for r in snapshot["records"]["research"] if r["institution_id"] in selected]

    seat_gap = sum(max(0, r["school_age_demand"] - r["capacity"]) for r in insts if r["school_age_demand"] is not None)
    unsafe_count = sum(1 for f in facilities if f["safety_status"].lower() in ("inspected_unsafe", "unsafe", "defect"))
    avail_h = sum(f["available_hours"] for f in facilities if f["functional"])
    used_h = sum(f["used_hours"] for f in facilities if f["functional"])
    iur_str = f"{100 * used_h / avail_h:.0f}%" if avail_h > 0 else "UNKNOWN"
    reusable_readers = sum(a["transferable_quantity"] for a in assets if a["asset_type"] == "reader" and a["safe"] and a["compatible"])
    unknown_dem = sum(1 for r in insts if r["school_age_demand"] is None)

    ui.kpis([
        {"label": "Verified seat gap", "value": f"{seat_gap:,}", "unit": "seats", "note": f"{unknown_dem} institution(s) with UNKNOWN demand", "tone": "#D97706" if seat_gap else "#166534"},
        {"label": "Safety flags", "value": str(unsafe_count), "unit": "facilities", "note": "Unsafe defects become mandatory repairs", "tone": "#B42318" if unsafe_count else "#166534"},
        {"label": "Facility utilization (IUR)", "value": iur_str, "note": f"{used_h} / {avail_h} functional hours" if avail_h else "No functional hours inventoried", "tone": "#2563EB"},
        {"label": "Reusable stock", "value": f"{reusable_readers:,}", "unit": "readers", "note": "Compatible safe transferable units (SDG 12)", "tone": "#0F766E"},
    ])

    left, right = st.columns([1.25, 1.0], gap="medium")
    with left:
        fig = _capacity_bar_fig(insts)
        ui.chart_card(
            fig,
            key="lp-c4-needs-chart",
            title="Verified demand vs safe functional seats",
            subtitle="Capacity shortages require verified demand; unsafe facilities have UNKNOWN utilization.",
            source=f"Snapshot {snapshot['snapshot_id']}",
            height=300,
        )
    with right:
        with ui.card("lp-c4-evidence"):
            ui.card_title("Recorded facility, asset & research evidence", "Derived directly from validated records — cannot be overridden below.")
            if facilities:
                st.dataframe(
                    [
                        {"Facility": f["facility_id"], "Type": f["facility_type"], "Safety": f["safety_status"],
                         "Used / Avail hrs": f"{f['used_hours']} / {f['available_hours']}"}
                        for f in facilities
                    ],
                    hide_index=True,
                    width="stretch",
                )
            else:
                st.caption("No facility inspection rows recorded for selected institutions (affected safety/lab projects will be marked Needs Verification).")
            if assets:
                st.dataframe(
                    [
                        {"Asset": a["asset_id"], "Type": a["asset_type"], "Transferable": a["transferable_quantity"],
                         "Safe & compatible": "Yes" if a["safe"] and a["compatible"] else "No"}
                        for a in assets
                    ],
                    hide_index=True,
                    width="stretch",
                )
            else:
                st.caption("No transferable asset inventory recorded (stock stays UNKNOWN).")
            st.caption(f"University research expenditure records in scope: {len(research)}")

    # Editable supplemental learning & delivery assumptions (only for selected roles!)
    ui.section(
        "Learning & practical-delivery assumptions",
        "Only questions relevant to your selected institution levels are shown. Replace example values with local records where available.",
    )
    cur_sup = draft["supplemental"]
    with st.form("lp_c4_needs_form"):
        prof = cur_sup["primary_proficiency"]
        sec_d, sec_s = cur_sup["secondary_practical"]
        ret = cur_sup["retention_pct"]
        col_gap = cur_sup["college_lab_access_gap"]
        col_p = cur_sup["college_practical"]
        tvet_p = cur_sup["tvet_practical"]
        res_ready = cur_sup["research_ready"]
        ind_ready = cur_sup["industry_partner_ready"]
        ind_j = cur_sup["industry_joint"]
        sust = cur_sup["sustainability_gap"]

        c_a, c_b = st.columns(2)
        if roles & {"rural_primary", "urban_primary"}:
            prof = c_a.number_input("Primary learners meeting foundational expectations · %", 0, 100, int(prof))
        if "secondary" in roles:
            ret = c_b.number_input("Secondary students staying through the year · %", 0, 100, int(ret))
            p1, p2 = st.columns(2)
            sec_d = p1.number_input("Secondary practical hours delivered", min_value=0, value=int(sec_d))
            sec_s = p2.number_input("Secondary practical hours scheduled", min_value=1, value=int(sec_s))
            sust = st.checkbox("Sustainability learning materials are needed (SDG 12)", value=bool(sust))
        if "college" in roles:
            col_gap = st.checkbox("College has an unmet lab access need", value=bool(col_gap))
            p1, p2 = st.columns(2)
            col_p = (
                p1.number_input("College practical hours delivered", min_value=0, value=int(col_p[0])),
                p2.number_input("College practical hours scheduled", min_value=1, value=int(col_p[1])),
            )
        if "tvet" in roles:
            p1, p2 = st.columns(2)
            tvet_p = (
                p1.number_input("TVET practical hours delivered", min_value=0, value=int(tvet_p[0])),
                p2.number_input("TVET practical hours scheduled", min_value=1, value=int(tvet_p[1])),
            )
        if "higher" in roles:
            h1, h2 = st.columns(2)
            res_ready = h1.checkbox("University research grant delivery is ready", value=bool(res_ready))
            ind_ready = h2.checkbox("Industry research partner is ready", value=bool(ind_ready))
            p1, p2 = st.columns(2)
            ind_j = (
                p1.number_input("Joint industry research projects", min_value=0, value=int(ind_j[0])),
                p2.number_input("Total active research projects", min_value=1, value=int(ind_j[1])),
            )

        reviewed = st.checkbox(
            "I have reviewed these need and delivery assumptions for this scenario",
            value=bool(draft.get("assumptions_reviewed", draft["source_mode"] == "demo")),
        )
        b1, b2 = st.columns([1, 2])
        go_back = b1.form_submit_button("← Back to Institutions", use_container_width=True)
        cont = b2.form_submit_button("Continue to Review & Rules →", type="primary", use_container_width=True)

    if go_back:
        _go_step(2)
        st.rerun()
    if cont:
        if draft["source_mode"] == "own" and not reviewed:
            st.error("Please confirm you have reviewed the need assumptions before continuing.")
            return
        if any(pair[0] > pair[1] for pair in ((sec_d, sec_s), col_p, tvet_p, ind_j)):
            st.error("Delivered or joint counts cannot exceed their scheduled or total count.")
            return
        draft["supplemental"] = {
            "primary_proficiency": prof,
            "secondary_practical": (sec_d, sec_s),
            "retention_pct": ret,
            "college_lab_access_gap": col_gap,
            "college_practical": col_p,
            "tvet_practical": tvet_p,
            "research_ready": res_ready,
            "industry_partner_ready": ind_ready,
            "industry_joint": ind_j,
            "sustainability_gap": sust,
        }
        draft["assumptions_reviewed"] = reviewed
        context["plan_stale"] = True
        _go_step(4)
        st.rerun()


# --------------------------------------------------------------------------- C5 Review & Rules
def _custom_projects_panel(draft, snapshot, context):
    cur = draft["currency"]
    u_lbl = ui.UNITS[draft["display_units"]][1]
    factor = ui.UNITS[draft["display_units"]][0]
    proposals = draft.setdefault("custom_projects", [])
    chosen = set(draft["selected_ids"])
    inst_map = {r["institution_id"]: r["name"] for r in snapshot["records"]["institutions"] if r["institution_id"] in chosen}
    if not inst_map:
        return

    if proposals:
        st.dataframe(
            [
                {
                    "ID": p["id"],
                    "Project": p["name"],
                    "Institution": inst_map.get(p["institution_id"], "Outside scope"),
                    f"Cost ({cur} {u_lbl})": round(p["cost"] / factor, 2),
                    "Evidence": next(lbl for lbl, pts in EVIDENCE.items() if pts == p["evidence"]),
                }
                for p in proposals
            ],
            hide_index=True,
            width="stretch",
        )
        labels = {f"{p['name']} ({p['id']})": p["id"] for p in proposals}
        c1, c2 = st.columns([3, 1])
        rem = c1.selectbox("Remove idea", list(labels), label_visibility="collapsed", key="lp_c5_rem_idea")
        if c2.button("Remove idea", use_container_width=True, key="lp_c5_rem_idea_btn"):
            proposals[:] = [p for p in proposals if p["id"] != labels[rem]]
            draft["costs_reviewed"] = False
            context["plan_stale"] = True
            st.rerun()

    with st.form("lp_c5_idea_form", clear_on_submit=True):
        a, b = st.columns(2)
        name = a.text_input("Investment action", placeholder="Example: Repair school library roof", key="lp_idea_name")
        inst_id = b.selectbox("Institution served", list(inst_map), format_func=inst_map.get, key="lp_idea_inst")
        a, b = st.columns(2)
        cat = a.selectbox("Purpose", IDEA_CATEGORIES, key="lp_idea_cat")
        cost_d = b.number_input(f"Estimated one-time cost · {cur} ({u_lbl})", min_value=0.01, value=1.0, step=0.25, format="%.2f", key="lp_idea_cost")
        st.caption("Transparent 30-point policy rubric inputs (judgments to review, not predicted outcomes):")
        a, b = st.columns(2)
        urg = a.selectbox("Strength of need", list(URGENCY), key="lp_idea_urg")
        eq = b.selectbox("Equity priority", list(EQUITY), key="lp_idea_eq")
        a, b = st.columns(2)
        res = a.selectbox("Use of existing resources", list(RESOURCE), key="lp_idea_res")
        rdy = b.selectbox("Delivery readiness", list(READINESS), key="lp_idea_rdy")
        a, b = st.columns(2)
        ev = a.selectbox("Evidence documentation", list(EVIDENCE), key="lp_idea_ev")
        src = b.text_input("Evidence note / record ID", placeholder="Example: Inspection report 2026", key="lp_idea_src")
        add_btn = st.form_submit_button("+ Add investment idea", type="secondary")

    if add_btn:
        if not name.strip() or not src.strip():
            st.error("Enter both the action name and an evidence note or record ID.")
        else:
            used = {p["id"] for p in proposals}
            idx = 1
            while f"USER-A{idx:02d}" in used:
                idx += 1
            proposals.append({
                "id": f"USER-A{idx:02d}",
                "name": name.strip(),
                "institution_id": inst_id,
                "category": cat.lower().replace(" ", "_"),
                "cost": int((Decimal(str(cost_d)) * factor).to_integral_value()),
                "need_percent": URGENCY[urg],
                "equity": EQUITY[eq],
                "resource": RESOURCE[res],
                "readiness": READINESS[rdy],
                "evidence": EVIDENCE[ev],
                "source_id": src.strip(),
            })
            draft["costs_reviewed"] = False
            context["plan_stale"] = True
            st.rerun()


def _step_review(services, snapshot, draft, context):
    cur = draft["currency"]
    u_lbl = ui.UNITS[draft["display_units"]][1]
    factor = ui.UNITS[draft["display_units"]][0]

    ui.section("Step 5 · Review, Projects & Constraints", "Review candidate project costs, add local investment ideas if needed, and run the constrained optimizer.")

    sal_minor = _salary_minor(snapshot, draft["selected_ids"])
    b = draft["budget"]
    total_minor = int(Decimal(str(b["total"])) * CRORE)
    prot_minor = int(Decimal(str(b["protected"])) * CRORE)
    comm_minor = int(Decimal(str(b["commitments"])) * CRORE)
    res_minor = int(Decimal(str(b["reserve"])) * CRORE)
    flex_minor = total_minor - sal_minor - prot_minor - comm_minor - res_minor

    ui.kpis([
        {"label": "Institutions", "value": str(len(draft["selected_ids"])), "tone": "#2563EB"},
        {"label": "Locked salary", "value": ui.money(sal_minor, currency=cur, context=context), "tone": "#64748B"},
        {"label": "Flexible funds", "value": ui.money(flex_minor, currency=cur, context=context), "tone": "#0F766E" if flex_minor >= 0 else "#B42318"},
        {"label": "Custom ideas added", "value": str(len(draft.get("custom_projects", []))), "tone": "#7C3AED"},
    ])

    # Prepare candidate cost table
    baseline = services.current_plan("baseline")
    orig_costs = {r["id"]: r["cost"] for r in baseline["problem"]["projects"]}
    chosen = set(draft["selected_ids"])
    selected_insts = {r["institution_id"]: r for r in snapshot["records"]["institutions"] if r["institution_id"] in chosen}
    selected_roles = {r.get("planning_role") for r in selected_insts.values()}

    stock = sum(
        r["transferable_quantity"]
        for r in snapshot["records"].get("assets", [])
        if r["institution_id"] in chosen and r["asset_type"] == "reader" and r["safe"] and r["compatible"]
    )
    orig_costs["A11"] = cost_resource_bundle(
        demand=400, transferable=stock, transfer_cost_bdt=200, new_cost_bdt=1000, other_cost_bdt=9_600_000
    )["total_project_cost_bdt"]

    proposal_rows = []
    for p in draft.get("custom_projects", []):
        if p["institution_id"] in selected_insts:
            orig_costs[p["id"]] = p["cost"]
            proposal_rows.append({"id": p["id"], "name": p["name"], "level": selected_insts[p["institution_id"]]["education_level"]})

    draft.setdefault("cost_overrides", {})
    cost_col_name = f"Cost ({cur} {u_lbl})"
    catalogue = pd.DataFrame([
        {
            "ID": r["id"],
            "Project": r["name"],
            "Level": ui.LEVEL_LABEL.get(r["level"], r["level"].title()),
            cost_col_name: round(
                (draft["cost_overrides"].get(r["id"], orig_costs[r["id"]] / CRORE) * CRORE) / factor,
                2,
            ),
        }
        for r in [*baseline["problem"]["projects"], *proposal_rows]
        if r["id"] not in PROJECT_ROLES or selected_roles.intersection(PROJECT_ROLES[r["id"]])
    ])

    with st.form("lp_c5_solve_form"):
        st.markdown("#### Candidate project costs")
        if catalogue.empty:
            st.warning("No candidate project matches the selected institution roles. Add a custom investment idea above.")
            edited = catalogue
        else:
            edited = st.data_editor(
                catalogue,
                hide_index=True,
                num_rows="fixed",
                width="stretch",
                disabled=["ID", "Project", "Level"],
                column_config={
                    cost_col_name: st.column_config.NumberColumn(cost_col_name, min_value=0.01, step=0.01, format="%.2f")
                },
            )
            st.caption(
                f"Costs shown in {cur} ({u_lbl}). Resource reuse project A11 automatically reflects recorded compatible stock unless overridden."
            )

        with st.expander("Advanced: minimum & maximum funding rules by level (collapsed by default)"):
            st.caption("Hard constraints respected by the optimizer. Never softened automatically; salary stays locked outside.")
            a, b_col, c = st.columns(3)
            fl = draft["floors"]
            cp = draft["caps"]
            p_fl = a.number_input(f"Primary min ({u_lbl})", 0.0, value=ui.display_from_crore(fl["primary"], context), step=0.5, format="%.2f")
            s_fl = b_col.number_input(f"Secondary min ({u_lbl})", 0.0, value=ui.display_from_crore(fl["secondary"], context), step=0.5, format="%.2f")
            c_fl = c.number_input(f"College min ({u_lbl})", 0.0, value=ui.display_from_crore(fl["college"], context), step=0.5, format="%.2f")
            a, b_col, c = st.columns(3)
            t_fl = a.number_input(f"TVET min ({u_lbl})", 0.0, value=ui.display_from_crore(fl["tvet"], context), step=0.5, format="%.2f")
            h_fl = b_col.number_input(f"Higher ed. min ({u_lbl})", 0.0, value=ui.display_from_crore(fl["higher"], context), step=0.5, format="%.2f")
            h_cp = c.number_input(f"Higher ed. max ({u_lbl})", 0.0, value=ui.display_from_crore(cp["higher"], context), step=0.5, format="%.2f")
            force_rep = st.checkbox("Require secondary lab replacement (A14) instead of repair (A04)", value=bool(draft["force_replacement"]))

        costs_ok = st.checkbox(
            "I have reviewed the candidate project costs and constraints for this scenario",
            value=bool(draft.get("costs_reviewed", draft["source_mode"] == "demo")),
        )

        b1, b2 = st.columns([1, 2])
        go_back = b1.form_submit_button("← Back to Needs", use_container_width=True)
        solve_btn = b2.form_submit_button("Generate recommendation →", type="primary", use_container_width=True, disabled=catalogue.empty)

    if go_back:
        _go_step(3)
        st.rerun()

    if solve_btn:
        if flex_minor < 0:
            st.error("Protected costs exceed the total budget. Return to Step 2.")
            return
        if h_cp < h_fl:
            st.error("Higher education maximum must be at least its minimum.")
            return
        if draft["source_mode"] == "own" and not draft.get("assumptions_reviewed"):
            st.error("Confirm your need assumptions in Step 4 before generating a recommendation.")
            return
        if draft["source_mode"] == "own" and not costs_ok:
            st.error("Confirm you have reviewed the project cost assumptions before generating a recommendation.")
            return

        costs_minor = {}
        for row in edited.to_dict("records"):
            try:
                amt = (Decimal(str(row[cost_col_name])) * factor).to_integral_value()
                if amt <= 0:
                    raise ValueError
                costs_minor[row["ID"]] = int(amt)
            except (InvalidOperation, ValueError, TypeError):
                st.error(f"{row['ID']}: enter a positive cost.")
                return

        draft["floors"] = {
            "primary": ui.crore_from_display(p_fl, context),
            "secondary": ui.crore_from_display(s_fl, context),
            "college": ui.crore_from_display(c_fl, context),
            "tvet": ui.crore_from_display(t_fl, context),
            "higher": ui.crore_from_display(h_fl, context),
        }
        draft["caps"] = {"higher": ui.crore_from_display(h_cp, context)}
        draft["force_replacement"] = force_rep
        draft["costs_reviewed"] = costs_ok
        draft["cost_overrides"] = {pid: amt / CRORE for pid, amt in costs_minor.items() if amt != orig_costs[pid]}
        changed_costs = {pid: {"cost": amt} for pid, amt in costs_minor.items() if amt != orig_costs[pid]}

        with st.spinner("Solving constrained portfolio and verifying all budget rules..."):
            try:
                services.solve_registry_plan(
                    selected_ids=draft["selected_ids"],
                    total_crore=b["total"],
                    protected_crore=b["protected"],
                    commitments_crore=b["commitments"],
                    reserve_crore=b["reserve"],
                    supplemental_inputs=draft["supplemental"],
                    floors=draft["floors"],
                    caps=draft["caps"],
                    project_overrides=changed_costs,
                    force_replacement=force_rep,
                    custom_projects=draft.get("custom_projects", []),
                )
            except ValueError as err:
                st.error(f"Check the planning rules: {err}")
                return

        navigate(context, "recommendation", subtab="rec_summary")
        st.rerun()

    with st.expander("Add a local investment idea (optional)", expanded=draft["source_mode"] == "own" and not draft.get("custom_projects")):
        _custom_projects_panel(draft, snapshot, context)


# --------------------------------------------------------------------------- Main controller
def render(services, context):
    services.ensure_demo_registry()
    if context.pop("wizard_reset_required", False):
        st.session_state.pop("plan_draft", None)
        st.session_state.pop("wizard_step", None)
    if context.pop("registry_editor_refresh_required", False):
        registry_view.load_draft(demo_registry())
        context["registry_draft_changed"] = False

    current_records = st.session_state.get("registry_current")
    if current_records is not None and context.get("validated_records") is not None and current_records != context["validated_records"]:
        context["registry_draft_changed"] = True
        context["plan_stale"] = True

    snapshot, draft = _ensure_draft(services, context)
    step = int(st.session_state.setdefault("wizard_step", 0))
    step = max(0, min(len(STEPS) - 1, step))

    mode_badge = ui.status_badge("USER_ENTERED" if draft["source_mode"] == "own" else "DEMO")
    ui.page_header(
        "Local Planning",
        "Build your education budget plan",
        "Five structured steps take you from budget and institution records to a verified, salary-protected recommendation.",
        badges=[mode_badge, ui.badge(f"FY {draft['fiscal_year']}", "neutral"), ui.badge(f"{draft['currency']} ({ui.UNITS[draft['display_units']][1]})", "neutral")],
    )

    with st.container():
        ui.context_strip([
            ("Plan", draft["plan_name"]),
            ("Scope", draft["plan_scope"]),
            ("Country", draft["country_code"]),
            ("Snapshot", snapshot["snapshot_id"]),
        ])
        if context.get("registry_draft_changed") and st.session_state.get("registry_current", {}).get("institutions"):
            ui.callout(
                "You edited the advanced institution table without validating. Validate your edits in Step 3 before generating a plan.",
                kind="warn",
                title="Unvalidated institution edits",
            )
        ui.stepper(STEPS, step, set(range(step)))
        with st.container(horizontal=True):
            for idx, label in enumerate(STEPS):
                disabled = idx > step and not (draft["source_mode"] == "demo" and idx <= 4)
                if st.button(f"{idx + 1}. {label}", key=f"lp_jump_{idx}", disabled=disabled or idx == step):
                    _go_step(idx)
                    st.rerun()

    if step == 0:
        _step_setup(services, snapshot, draft, context)
    elif step == 1:
        _step_budget(services, snapshot, draft, context)
    elif step == 2:
        _step_institutions(services, snapshot, draft, context)
    elif step == 3:
        _step_needs(services, snapshot, draft, context)
    else:
        _step_review(services, snapshot, draft, context)
