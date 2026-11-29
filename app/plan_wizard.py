"""Four-step registry-linked budget wizard for the public simulated demo."""

from decimal import Decimal, InvalidOperation

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import manual_registry
from app.demo.portfolio_registry import demo_registry
from app.views.intelligence import registry as registry_view
from edumesh.demo import BASE, CAPS_CRORE, FLOORS_CRORE
from app.ui import intro


CRORE = 10_000_000
STEPS = ("1 · Budget", "2 · Institutions", "3 · Needs", "4 · Recommendation")
SOURCE_OPTIONS = {"demo": "Use the guided example", "own": "Enter my institutions"}
SUPPLEMENTAL = {
    "primary_proficiency", "secondary_practical", "retention_pct",
    "college_lab_access_gap", "college_practical", "tvet_practical",
    "research_ready", "industry_partner_ready", "industry_joint", "sustainability_gap",
}


def _draft(services, context):
    snapshot = services.ensure_demo_registry()
    if "registry_current" not in st.session_state and context.get("validated_records"):
        registry_view.load_draft(context.get("validated_records") or demo_registry())
        context["registry_draft_changed"] = False
    draft = st.session_state.get("plan_draft")
    if draft is None or draft.get("snapshot_id") != snapshot["snapshot_id"]:
        baseline = services.current_plan("baseline")
        draft = {
            "snapshot_id": snapshot["snapshot_id"],
            "source_mode": "own" if context.get("scenario_origin") == "USER_ENTERED" else "demo",
            "budget": {"total": 100.0, "protected": 10.0, "commitments": 0.0, "reserve": 5.0},
            "selected_ids": [row["institution_id"] for row in snapshot["records"]["institutions"]],
            "supplemental": {key: BASE[key] for key in SUPPLEMENTAL},
            "floors": dict(FLOORS_CRORE), "caps": dict(CAPS_CRORE),
            "force_replacement": False,
            "costs": {row["id"]: row["cost"] / CRORE for row in baseline["problem"]["projects"]},
        }
        st.session_state["plan_draft"] = draft
        st.session_state["wizard_step"] = 0
    return snapshot, draft


def _salary(snapshot, selected_ids):
    chosen = set(selected_ids)
    return sum(row["locked_salary"] for row in snapshot["records"]["institutions"]
               if row["institution_id"] in chosen)


def _step(number):
    st.session_state["wizard_step"] = number
    st.rerun()


def _back(number):
    st.button("← Back", on_click=_step, args=(number,))


def _waterfall(total, salary, protected, commitments, reserve):
    figure = go.Figure(go.Waterfall(
        x=["Total", "Salary", "Other protected", "Commitments", "Reserve", "For projects"],
        measure=["absolute", "relative", "relative", "relative", "relative", "total"],
        y=[total, -salary, -protected, -commitments, -reserve, 0],
        text=[f"{value:,.2f} cr" for value in
              (total, salary, protected, commitments, reserve,
               max(0, total - salary - protected - commitments - reserve))],
        connector={"line": {"color": "#94A3B8"}},
        increasing={"marker": {"color": "#0E7490"}},
        decreasing={"marker": {"color": "#153047"}},
        totals={"marker": {"color": "#087D78"}},
    ))
    figure.update_layout(height=320, margin=dict(l=10, r=10, t=20, b=10),
                         yaxis_title="Crore BDT", showlegend=False)
    st.plotly_chart(figure, width="stretch")


def _budget(services, snapshot, draft, context):
    st.subheader("Start with your budget")
    st.write("All amounts are in crore BDT. We protect salaries and obligations before recommending any new investment.")
    st.session_state.setdefault("planning_source_mode", draft["source_mode"])
    source = st.radio("Choose the information you want to use", list(SOURCE_OPTIONS),
                      format_func=SOURCE_OPTIONS.get, horizontal=True,
                      key="planning_source_mode")
    if source != draft["source_mode"]:
        context["plan_stale"] = True
        if source == "demo":
            services.reset_demo_registry()
            registry_view.load_draft(demo_registry())
            context["registry_draft_changed"] = False
            context["scenario_origin"] = "DEMO"
            st.rerun()
        draft["source_mode"] = "own"
        draft["selected_ids"] = []
        draft["floors"] = {level: 0 for level in FLOORS_CRORE}
        draft["caps"] = {"higher": draft["budget"]["total"]}
    salary_known = source == "demo" or bool(draft["selected_ids"])
    salary = _salary(snapshot, draft["selected_ids"]) / CRORE if salary_known else 0
    if not salary_known:
        st.info("Next, add your institutions. Their salary total will be protected automatically before a recommendation is generated.")
    with st.form("wizard_budget"):
        a, b = st.columns(2)
        total = a.number_input("Total budget · crore BDT", min_value=0.0,
                               value=float(draft["budget"]["total"]), step=1.0, format="%.2f")
        protected = b.number_input("Other protected costs · crore BDT", min_value=0.0,
                                   value=float(draft["budget"]["protected"]), step=1.0, format="%.2f")
        a, b = st.columns(2)
        commitments = a.number_input("Existing commitments · crore BDT", min_value=0.0,
                                     value=float(draft["budget"]["commitments"]), step=1.0, format="%.2f",
                                     help="Do not count an obligation already included under other protected costs.")
        reserve = b.number_input("Reserve · crore BDT", min_value=0.0,
                                 value=float(draft["budget"]["reserve"]), step=1.0, format="%.2f")
        locked, flexible = st.columns(2)
        locked.metric("Protected salary from institutions", f"{salary:,.2f} cr" if salary_known else "Add institutions next")
        room = total - salary - protected - commitments - reserve
        flexible.metric("Available for projects" if salary_known else "Before salary is added",
                        f"{max(0, room):,.2f} cr")
        submitted = st.form_submit_button("Continue to institutions →", type="primary")
    if room < 0:
        st.error(f"Protected costs exceed the total by {-room:,.2f} cr. Correct the budget; salary has not changed.")
    else:
        if salary_known:
            _waterfall(total, salary, protected, commitments, reserve)
            st.caption("Total − salary − other protected costs − commitments − reserve = funds available for projects.")
        else:
            st.caption("This is provisional. The institution salary total is added in the next step.")
    if submitted:
        if room < 0:
            return
        draft["budget"] = {"total": total, "protected": protected,
                           "commitments": commitments, "reserve": reserve}
        context["plan_stale"] = True
        _step(1)


def _institutions(services, snapshot, draft, context):
    if draft["source_mode"] == "own":
        _back(0)
        manual_registry.render(services, context, draft)
        return
    st.subheader("Choose institutions in the sample")
    st.write("These six fictional records show how salaries and existing resources affect the recommendation. Keep or remove any institution.")
    rows = snapshot["records"]["institutions"]
    names = {row["institution_id"]: f"{row['name']} · {row['education_level'].title()}" for row in rows}
    selected = st.multiselect("Institutions in this funding scope", list(names),
                              default=draft["selected_ids"], format_func=names.get,
                              key=f"wizard_selected_{snapshot['snapshot_id']}")
    if selected:
        chosen = set(selected)
        shown = [row for row in rows if row["institution_id"] in chosen]
        st.dataframe([
            {"Institution": row["name"], "Level": row["education_level"].title(),
             "Type": (row.get("planning_role") or "UNKNOWN").replace("_", " ").title(),
             "Demand": row["school_age_demand"], "Safe seats": row["capacity"],
             "Seat gap": (max(0, row["school_age_demand"] - row["capacity"])
                          if row["school_age_demand"] is not None else None),
             "Protected salary · cr": row["locked_salary"] / CRORE}
            for row in shown
        ], hide_index=True, width="stretch")
        total_salary = _salary(snapshot, selected)
        st.metric("Protected salary for selected institutions", f"{total_salary / CRORE:,.2f} cr")
    else:
        st.warning("Choose at least one institution before continuing.")
    st.caption("SIMULATED sample · salaries and capacity feed the optimizer directly.")
    left, middle, right = st.columns(3)
    with left:
        _back(0)
    if middle.button("Edit sample records"):
        context["navigate_to"] = "Institution Intelligence"
        st.rerun()
    if right.button("Continue to needs →", type="primary", disabled=not selected):
        draft["selected_ids"] = selected
        context["plan_stale"] = True
        _step(2)


def _pair(label, values, *, first="Delivered", second="Scheduled"):
    a, b = st.columns(2)
    return (a.number_input(f"{label}: {first.lower()}", min_value=0, value=int(values[0])),
            b.number_input(f"{label}: {second.lower()}", min_value=1, value=int(values[1])))


def _needs(snapshot, draft, context):
    st.subheader("Check what the institutions need")
    selected = set(draft["selected_ids"])
    institutions = [row for row in snapshot["records"]["institutions"]
                    if row["institution_id"] in selected]
    st.dataframe([
        {"Institution": row["name"], "Recorded situation":
         (f"{row['school_age_demand']:,} demand · {row['capacity']:,} safe seats"
          if row["school_age_demand"] is not None else f"Demand UNKNOWN · {row['capacity']:,} seats"),
         "Need to review": (f"{max(0, row['school_age_demand'] - row['capacity']):,} seat gap"
                            if row["school_age_demand"] is not None else "Verify demand"),
         "Status": row["data_status"]}
        for row in institutions
    ], hide_index=True, width="stretch")
    facilities = [row for row in snapshot["records"]["facilities"] if row["institution_id"] in selected]
    assets = [row for row in snapshot["records"].get("assets", []) if row["institution_id"] in selected]
    research = [row for row in snapshot["records"]["research"] if row["institution_id"] in selected]
    with st.expander("Inspected facilities, reusable assets and research sources"):
        st.dataframe([
            {"Facility": row["facility_id"], "Type": row["facility_type"],
             "Safety": row["safety_status"], "Used / available hours":
             f"{row['used_hours']} / {row['available_hours']}", "Source": row["source_id"]}
            for row in facilities], hide_index=True, width="stretch")
        st.dataframe([
            {"Asset": row["asset_id"], "Type": row["asset_type"],
             "Transferable": row["transferable_quantity"], "Safe": row["safe"],
             "Compatible": row["compatible"], "Source": row["source_id"]}
            for row in assets], hide_index=True, width="stretch")
        st.caption(f"Research spending records for selected universities: {len(research)}")
    origin = "self-reported" if draft["source_mode"] == "own" else "simulated sample"
    st.caption(f"The institution facts above are {origin}. The learning and delivery figures below are example starting values; change them to match your scenario.")
    current = draft["supplemental"]
    with st.form("wizard_needs"):
        a, b, c = st.columns(3)
        proficiency = a.number_input("Primary proficiency · %", min_value=0, max_value=100,
                                     value=int(current["primary_proficiency"]))
        secondary_delivered = b.number_input("Secondary practical hours delivered", min_value=0,
                                             value=int(current["secondary_practical"][0]))
        secondary_scheduled = c.number_input("Secondary practical hours scheduled", min_value=1,
                                             value=int(current["secondary_practical"][1]))
        with st.expander("More simulated need assumptions"):
            retention = st.number_input("Secondary retention · %", min_value=0, max_value=100,
                                        value=int(current["retention_pct"]))
            college_gap = st.checkbox("College lab access is insufficient", value=current["college_lab_access_gap"])
            college_practical = _pair("College practical hours", current["college_practical"])
            tvet_practical = _pair("TVET practical hours", current["tvet_practical"])
            research_ready = st.checkbox("University research grant delivery is ready",
                                         value=current["research_ready"])
            industry_ready = st.checkbox("Industry partner is ready", value=current["industry_partner_ready"])
            industry_joint = _pair("Industry research projects", current["industry_joint"],
                                   first="Joint", second="Total")
            sustainability = st.checkbox("Sustainability learning materials are needed",
                                         value=current["sustainability_gap"])
        reviewed = st.checkbox("I have reviewed these need assumptions for this scenario",
                               value=draft.get("assumptions_reviewed", False),
                               help="For your own institutions, replace example figures with your best available records before continuing.")
        submitted = st.form_submit_button("Continue to review →", type="primary")
    _back(1)
    if submitted:
        if draft["source_mode"] == "own" and not reviewed:
            st.error("Review and confirm the need assumptions before continuing.")
            return
        if any(pair[0] > pair[1] for pair in
               ((secondary_delivered, secondary_scheduled), college_practical,
                tvet_practical, industry_joint)):
            st.error("Delivered or joint counts cannot exceed their scheduled or total count.")
            return
        draft["supplemental"] = {
            "primary_proficiency": proficiency,
            "secondary_practical": (secondary_delivered, secondary_scheduled),
            "retention_pct": retention, "college_lab_access_gap": college_gap,
            "college_practical": college_practical, "tvet_practical": tvet_practical,
            "research_ready": research_ready, "industry_partner_ready": industry_ready,
            "industry_joint": industry_joint, "sustainability_gap": sustainability,
        }
        draft["assumptions_reviewed"] = reviewed
        context["plan_stale"] = True
        _step(3)


def _rules(services, snapshot, draft, context):
    st.subheader("Review and create your recommendation")
    salary = _salary(snapshot, draft["selected_ids"]) / CRORE
    budget = draft["budget"]
    flexible = budget["total"] - salary - budget["protected"] - budget["commitments"] - budget["reserve"]
    a, b, c = st.columns(3)
    a.metric("Institutions", len(draft["selected_ids"]))
    b.metric("Salary protected", f"{salary:.2f} cr")
    c.metric("Available for projects", f"{flexible:.2f} cr")
    st.caption("Projects and costs are illustrative scenario options. You can adjust the advanced rules below; salaries stay protected.")
    with st.form("wizard_rules"):
        with st.expander("Advanced: minimum funding and limits"):
            a, b, c = st.columns(3)
            primary = a.number_input("Primary minimum · cr", min_value=0.0,
                                     value=float(draft["floors"]["primary"]), step=1.0, format="%.2f")
            secondary = b.number_input("Secondary minimum · cr", min_value=0.0,
                                       value=float(draft["floors"]["secondary"]), step=1.0, format="%.2f")
            college = c.number_input("College minimum · cr", min_value=0.0,
                                     value=float(draft["floors"]["college"]), step=1.0, format="%.2f")
            a, b, c = st.columns(3)
            tvet = a.number_input("TVET minimum · cr", min_value=0.0,
                                  value=float(draft["floors"]["tvet"]), step=1.0, format="%.2f")
            higher = b.number_input("Higher education minimum · cr", min_value=0.0,
                                    value=float(draft["floors"]["higher"]), step=1.0, format="%.2f")
            higher_cap = c.number_input("Higher education maximum · cr", min_value=0.0,
                                        value=float(draft["caps"]["higher"]), step=1.0, format="%.2f")
            replacement = st.checkbox("Require secondary lab replacement instead of repair",
                                      value=draft["force_replacement"])
        with st.expander("Advanced: revise illustrative project costs"):
            baseline = services.current_plan("baseline")
            original_costs = {row["id"]: row["cost"] for row in baseline["problem"]["projects"]}
            catalogue = pd.DataFrame([
                {"ID": row["id"], "Project": row["name"], "Level": row["level"].title(),
                 "Cost (cr)": draft["costs"].get(row["id"], row["cost"] / CRORE)}
                for row in baseline["problem"]["projects"]
            ])
            edited = st.data_editor(
                catalogue, hide_index=True, num_rows="fixed", width="stretch",
                disabled=["ID", "Project", "Level"],
                column_config={"Cost (cr)": st.column_config.NumberColumn(
                    "Cost (cr)", min_value=0.01, step=0.01, format="%.2f")},
            )
        submitted = st.form_submit_button("See my recommendation →", type="primary")
    _back(2)
    if submitted:
        if flexible < 0:
            st.error("The budget cannot cover protected costs. Return to the budget step.")
            return
        if higher_cap < higher:
            st.error("Higher education maximum must be at least its minimum.")
            return
        if draft["source_mode"] == "own" and not draft.get("assumptions_reviewed"):
            st.error("Review the need assumptions in the previous step before generating a recommendation.")
            return
        costs = {}
        for row in edited.to_dict("records"):
            try:
                amount = Decimal(str(row["Cost (cr)"])) * CRORE
                if not amount.is_finite() or amount <= 0 or amount != amount.to_integral_value():
                    raise ValueError
                costs[row["ID"]] = int(amount)
            except (InvalidOperation, ValueError, TypeError):
                st.error(f"{row['ID']}: enter a positive cost in crore BDT.")
                return
        draft["floors"] = {"primary": primary, "secondary": secondary,
                           "college": college, "tvet": tvet, "higher": higher}
        draft["caps"] = {"higher": higher_cap}
        draft["force_replacement"] = replacement
        draft["costs"] = {pid: amount / CRORE for pid, amount in costs.items()}
        changed_costs = {pid: {"cost": amount} for pid, amount in costs.items()
                         if amount != original_costs[pid]}
        try:
            services.solve_registry_plan(
                selected_ids=draft["selected_ids"], total_crore=budget["total"],
                protected_crore=budget["protected"],
                commitments_crore=budget["commitments"], reserve_crore=budget["reserve"],
                supplemental_inputs=draft["supplemental"], floors=draft["floors"],
                caps=draft["caps"],
                project_overrides=changed_costs,
                force_replacement=replacement,
            )
        except ValueError as error:
            st.error(f"Check the planning rules: {error}")
            return
        context["navigate_to"] = "Recommended Allocation"
        st.rerun()


def render(services, context):
    intro("Your plan", "Plan a Budget",
          "Four guided steps take you from a budget to a recommendation you can inspect and change.")
    services.ensure_demo_registry()
    if context.pop("wizard_reset_required", False):
        st.session_state.pop("plan_draft", None)
        st.session_state.pop("wizard_step", None)
        st.session_state.pop("planning_source_mode", None)
    if context.pop("registry_editor_refresh_required", False):
        registry_view.load_draft(demo_registry())
        context["registry_draft_changed"] = False
    current_records = st.session_state.get("registry_current")
    if (current_records is not None and context.get("validated_records") is not None
            and current_records != context["validated_records"]):
        context["registry_draft_changed"] = True
        context["plan_stale"] = True
    if context.get("registry_draft_changed") and st.session_state.get("registry_current", {}).get("institutions"):
        st.warning("Institution edits are not validated yet. Validate them before generating another plan.")
        if st.button("Open institution registry"):
            context["navigate_to"] = "Institution Intelligence"
            st.rerun()
        return
    snapshot, draft = _draft(services, context)
    if any("planning_role" not in row for row in snapshot["records"]["institutions"]):
        st.error("This session contains an older institution snapshot. Reload the complete simulated registry to continue.")
        if st.button("Reload complete demo registry", type="primary"):
            services.reset_demo_registry()
            registry_view.load_draft(demo_registry())
            context["registry_draft_changed"] = False
            st.rerun()
        return
    number = st.session_state.setdefault("wizard_step", 0)
    st.progress((number + 1) / len(STEPS), text=STEPS[number])
    st.caption(f"{snapshot['data_mode']} · {snapshot['observation_period']} · BDT crore · {snapshot['snapshot_id']}")
    if number == 0:
        _budget(services, snapshot, draft, context)
    elif number == 1:
        _institutions(services, snapshot, draft, context)
    elif number == 2:
        _needs(snapshot, draft, context)
    else:
        _rules(services, snapshot, draft, context)
