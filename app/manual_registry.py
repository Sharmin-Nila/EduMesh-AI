"""Plain-language institution entry for a self-reported planning scenario."""

from decimal import Decimal

import streamlit as st

from app.views.intelligence import registry as registry_view


CRORE = 10_000_000
ROLES = {
    "Rural primary school": ("rural_primary", "primary", "school"),
    "Urban primary school": ("urban_primary", "primary", "school"),
    "Secondary school": ("secondary", "secondary", "school"),
    "College": ("college", "college", "college"),
    "Technical or vocational institute": ("tvet", "tvet", "institute"),
    "University": ("higher", "higher", "university"),
}


def _empty():
    return {"institutions": [], "facilities": [], "research": [], "assets": []}


def _money(crore):
    return str(int(Decimal(str(crore)) * CRORE))


def _next_id(records):
    used = {row["institution_id"] for row in records["institutions"]}
    number = 1
    while f"USER-{number:03d}" in used:
        number += 1
    return f"USER-{number:03d}"


def _add_form(records, draft):
    st.subheader("Add an institution")
    role_label = st.selectbox("What kind of institution is it?", list(ROLES),
                              key="manual_institution_role")
    role, level, kind = ROLES[role_label]
    with st.form("manual_institution_form", clear_on_submit=True):
        a, b = st.columns(2)
        name = a.text_input("Institution name", placeholder="Example: North Primary School")
        district = b.text_input("District or service area", placeholder="Example: Rajshahi")
        a, b, c = st.columns(3)
        enrolment = a.number_input("Students currently enrolled", min_value=0, value=500, step=25)
        capacity = b.number_input("Safe places available", min_value=0, value=500, step=25,
                                  help="Places that can be used safely now, not planned future seats.")
        teachers = c.number_input("Teaching staff (full-time equivalent)", min_value=0.0,
                                  value=20.0, step=1.0)
        a, b = st.columns(2)
        demand_unknown = a.checkbox("Demand is not known yet")
        demand = b.number_input("Learners who need a place", min_value=0, value=600, step=25,
                                help="Use the same area and period as safe places.")
        salary = st.number_input("Annual protected salary · crore BDT", min_value=0.0,
                                 value=2.0, step=0.25, format="%.2f",
                                 help="The optimizer keeps this money outside project funding.")
        safety = "Not checked"
        repair_lab = False
        repair_cost = 0.0
        available = used = 0
        life = 0
        readers = 0
        research_known = False
        research_actual = research_total = 0.0
        with st.expander("Optional: evidence about buildings, equipment, or research"):
            if role == "rural_primary":
                safety = st.selectbox("Building safety", ("Not checked", "Checked: safe", "Checked: unsafe"))
            if role == "secondary":
                repair_lab = st.checkbox("An inspected teaching lab can be repaired")
                a, b, c = st.columns(3)
                repair_cost = a.number_input("Lab repair cost · crore BDT", min_value=0.0,
                                             value=0.5, step=0.1, format="%.2f")
                available = b.number_input("Lab hours available", min_value=0, value=40)
                used = c.number_input("Lab hours used", min_value=0, value=10)
                life = st.number_input("Useful years after repair", min_value=0, value=5)
                readers = st.number_input("Safe compatible readers available to share",
                                          min_value=0, value=0)
            if role == "higher":
                research_known = st.checkbox("Research spending records are available")
                a, b = st.columns(2)
                research_actual = a.number_input("Actual research spending · crore BDT",
                                                  min_value=0.0, value=1.0, step=0.1)
                research_total = b.number_input("Total university expenditure · crore BDT",
                                                 min_value=0.0, value=20.0, step=1.0)
        submitted = st.form_submit_button("Add institution", type="primary")
    if not submitted:
        return
    if not name.strip() or not district.strip():
        st.error("Enter an institution name and a district or service area.")
        return
    if repair_lab and (repair_cost <= 0 or life <= 0 or used > available):
        st.error("For a repairable lab, enter a positive repair cost and useful life; used hours cannot exceed available hours.")
        return
    if research_known and (research_total <= 0 or research_actual > research_total):
        st.error("Total university expenditure must be positive and at least actual research spending.")
        return
    pid = _next_id(records)
    fiscal_year = draft["fiscal_year"]
    records["institutions"].append({
        "institution_id": pid, "name": name.strip(), "country_code": "BGD",
        "district_code": district.strip(), "education_level": level,
        "institution_type": kind, "fiscal_year": fiscal_year,
        "enrolment": str(enrolment), "capacity": str(capacity),
        "school_age_demand": "" if demand_unknown else str(demand),
        "teacher_fte": str(teachers), "locked_salary": _money(salary),
        "currency": "BDT", "verified_by": "self-report (unverified)",
        "data_status": "USER_REPORTED", "planning_role": role,
        "source_id": f"USER-ENTRY-{pid}",
    })
    if safety != "Not checked":
        records["facilities"].append({
            "facility_id": f"{pid}-ROOM", "institution_id": pid, "period": fiscal_year,
            "facility_type": "classroom",
            "safety_status": "unsafe" if safety == "Checked: unsafe" else "self_checked_safe",
            "functional": "false" if safety == "Checked: unsafe" else "true",
            "available_hours": "0", "used_hours": "0", "safe_seats": "0",
            "repair_cost_bdt": "0", "remaining_life_years": "10",
            "source_id": f"USER-ENTRY-{pid}",
        })
    if role == "secondary" and repair_lab:
        records["facilities"].append({
            "facility_id": f"{pid}-LAB", "institution_id": pid, "period": fiscal_year,
            "facility_type": "teaching_lab", "safety_status": "self_checked_repairable",
            "functional": "true", "available_hours": str(available),
            "used_hours": str(used), "safe_seats": "0",
            "repair_cost_bdt": _money(repair_cost),
            "remaining_life_years": str(life), "source_id": f"USER-ENTRY-{pid}",
        })
    if role == "secondary" and readers:
        records["assets"].append({
            "asset_id": f"{pid}-READERS", "institution_id": pid, "period": fiscal_year,
            "asset_type": "reader", "quantity": str(readers),
            "transferable_quantity": str(readers), "safe": "true",
            "compatible": "true", "source_id": f"USER-ENTRY-{pid}",
        })
    if role == "higher" and research_known:
        records["research"].append({
            "institution_id": pid, "country_code": "BGD", "year": fiscal_year[:4],
            "fiscal_year": fiscal_year, "research_budget": _money(research_actual),
            "actual_research_spending": _money(research_actual),
            "total_expenditure": _money(research_total), "currency": "BDT",
            "researchers_fte": "0", "research_grants": "0",
            "projects_completed": "0", "phd_students": "0",
            "industry_funded_rd": "0", "source_url": f"USER-ENTRY-{pid}",
            "data_status": "USER_REPORTED",
        })
    st.rerun()


def render(services, context, draft):
    records = st.session_state.setdefault("manual_registry_records", _empty())
    st.info("These are self-reported scenario inputs. EduMesh will use them immediately for a budget recommendation, but the example project catalogue and its costs still need local review before a real decision.")
    if records["institutions"]:
        st.subheader(f"Your institutions · {len(records['institutions'])}")
        st.dataframe([
            {"Institution": row["name"], "Type": row["planning_role"].replace("_", " ").title(),
             "Area": row["district_code"], "Demand": row["school_age_demand"] or "UNKNOWN",
             "Safe places": row["capacity"],
             "Protected salary · cr": int(row["locked_salary"]) / CRORE}
            for row in records["institutions"]
        ], hide_index=True, width="stretch")
        ids = {f"{row['name']} ({row['institution_id']})": row["institution_id"]
               for row in records["institutions"]}
        left, right = st.columns([3, 1])
        remove = left.selectbox("Remove an institution", list(ids), label_visibility="collapsed")
        if right.button("Remove selected", use_container_width=True):
            pid = ids[remove]
            for table in records:
                records[table] = [row for row in records[table] if row["institution_id"] != pid]
            draft["custom_projects"] = [row for row in draft.get("custom_projects", [])
                                         if row["institution_id"] != pid]
            st.rerun()
    _add_form(records, draft)
    st.divider()
    salary = sum(int(row["locked_salary"]) for row in records["institutions"]) / CRORE
    st.metric("Salary protected from your institutions", f"{salary:,.2f} cr")
    budget = draft["budget"]
    remaining = budget["total"] - salary - budget["protected"] - budget["commitments"] - budget["reserve"]
    if remaining < 0:
        st.error(f"These institutions add {salary:,.2f} cr of protected salary. The budget is short by {-remaining:,.2f} cr; go back and raise the budget or revise the institution records.")
    elif records["institutions"]:
        st.caption(f"{remaining:,.2f} cr remains available for example investments under your budget.")
    if st.button("Continue with my institutions →", type="primary",
                 disabled=not records["institutions"] or remaining < 0):
        result = services.validate_registry(records)
        if result["status"] != "VALID":
            st.error("Please correct the institution records before continuing.")
            st.dataframe(result["errors"], hide_index=True)
            return
        context["snapshot_id"] = result["snapshot_id"]
        context["scenario_origin"] = "USER_ENTERED"
        context["demo_registry_loaded"] = False
        registry_view.load_draft(records)
        context["registry_draft_changed"] = False
        draft["snapshot_id"] = result["snapshot_id"]
        draft["selected_ids"] = [row["institution_id"] for row in records["institutions"]]
        draft["floors"] = {level: 0 for level in ("primary", "secondary", "college", "tvet", "higher")}
        draft["caps"] = {"higher": max(0, budget["total"])}
        context["plan_stale"] = True
        st.session_state["wizard_step"] = 2
        st.rerun()
