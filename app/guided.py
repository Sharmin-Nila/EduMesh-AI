"""A short, explainable journey through the fictional V4 planning case."""

import altair as alt
from decimal import Decimal, InvalidOperation
import pandas as pd
import streamlit as st

from app.plan_presentation import (
    CRORE, budget_distribution, category_distribution, level_distribution, selected_projects,
)
from edumesh.demo import BASE, CAPS_CRORE, FLOORS_CRORE
from app.ui import hero
from app.demo.portfolio_registry import demo_registry
from app.views.intelligence import registry as registry_view
from app import world_view


def _cr(amount):
    return f"{amount / CRORE:,.2f} cr"


def _next(context, page):
    context["navigate_to"] = page


def _current(services, context):
    return services.current_plan(context.get("planning_preview_scenario", "baseline"))


def _story_card(title, body):
    with st.container(border=True):
        st.markdown(f"**{title}**")
        st.write(body)


def start(services, context):
    services.ensure_demo_registry()
    hero(
        "Education planning · Bangladesh",
        "Make every education investment count.",
        "Enter a budget and the institutions it serves. EduMesh recommends a feasible mix "
        "of example investments, shows the complete distribution, and explains each choice.",
    )
    action, sample, evidence = st.columns(3)
    if action.button("Build my budget plan →", type="primary", use_container_width=True):
        context["navigate_to"] = "Plan a Budget"
        st.rerun()
    if sample.button("See a sample recommendation", use_container_width=True):
        snapshot = services.reset_demo_registry()
        registry_view.load_draft(demo_registry())
        context["registry_draft_changed"] = False
        context["registry_editor_refresh_required"] = False
        services.solve_registry_plan(
            selected_ids=[row["institution_id"] for row in snapshot["records"]["institutions"]],
            total_crore=100, protected_crore=10, commitments_crore=0,
            reserve_crore=5, supplemental_inputs={}, floors=FLOORS_CRORE,
            caps=CAPS_CRORE,
        )
        context["navigate_to"] = "Recommended Allocation"
        st.rerun()
    if evidence.button("Explore education data", use_container_width=True):
        context["navigate_to"] = "Education Intelligence"
        st.rerun()
    if context.get("custom_scenario") and not context.get("plan_stale"):
        st.success("A recommendation is ready. Continue to the allocation or review your inputs.")

    st.subheader("A clear path from facts to a decision")
    for column, title, body in zip(
        st.columns(3),
        ("1  Set the budget", "2  Choose institutions", "3  Review the recommendation"),
        ("Protect salaries and commitments before allocating project funds.",
         "Use the sample or enter your own Bangladesh institution records.",
         "See the entire budget, funded and deferred actions, reasons, and alternatives."),
    ):
        with column:
            _story_card(title, body)
    st.caption("Demo records and candidate project costs are illustrative. This is scenario planning, not a forecast of learning gains or spending approval.")
    with st.expander("Why local records matter · historical context"):
        world_view.render_globe(services)
        bangladesh = services.country_profile("BGD")
        niger = services.country_profile("NER")
        b, n = st.columns(2)
        b.metric("Bangladesh · learning-adjusted years (2020)",
                 f"{next(m for m in bangladesh['metrics'] if m['metric_id'] == 'LAYS')['value']:.2f}")
        n.metric("Niger · learning-adjusted years (2020)",
                 f"{next(m for m in niger['metrics'] if m['metric_id'] == 'LAYS')['value']:.2f}")
        st.write("These historical national measures flag questions to investigate. They cannot identify a local building or predict the effect of a budget choice.")


def _number(label, value, *, help_text=None, step=1.0, maximum=None):
    return st.number_input(label, min_value=0.0, max_value=maximum,
                           value=float(value), step=step, format="%.2f",
                           help=help_text)


def _whole(label, value, *, maximum=None, help_text=None, minimum=0):
    return st.number_input(label, min_value=minimum, max_value=maximum,
                           value=int(value), step=1, help=help_text)


def _pair(label, values, *, first_label="Delivered", second_label="Scheduled"):
    first_col, second_col = st.columns(2)
    delivered = first_col.number_input(f"{label}: {first_label.lower()}", min_value=0,
                                   value=int(values[0]), step=1)
    scheduled = second_col.number_input(f"{label}: {second_label.lower()}", min_value=1,
                                    value=int(values[1]), step=1)
    return delivered, scheduled


def inputs(services, context):
    run = _current(services, context)
    source = run["inputs"]
    budget = run["problem"]["budget"]
    floors = run["problem"]["floors"]
    caps = run["problem"]["caps"]
    st.caption("STEP 1 OF 3 · PLAN INPUTS")
    st.header("Describe the budget and the needs")
    st.write("Start with the fictional reference values, change an input, then calculate a new allocation.")
    with st.form("guided_plan_form"):
        st.subheader("A. Budget envelope")
        left, middle, right = st.columns(3)
        total = left.number_input("Total budget · crore BDT", min_value=0.0,
                                  value=budget["total"] / CRORE, step=1.0, format="%.2f")
        salary = middle.number_input("Annual salary and benefits · crore BDT", min_value=0.0,
                                     value=budget["salary"] / CRORE, step=1.0, format="%.2f",
                                     help="Protected from project allocation. Confirm against payroll for a real scope.")
        protected = right.number_input("Other protected costs · crore BDT", min_value=0.0,
                                       value=budget["protected"] / CRORE, step=1.0, format="%.2f")
        left, middle, right = st.columns(3)
        commitments = left.number_input("Existing commitments · crore BDT", min_value=0.0,
                                        value=budget["commitments"] / CRORE, step=1.0, format="%.2f")
        reserve = middle.number_input("Reserve · crore BDT", min_value=0.0,
                                      value=budget["reserve"] / CRORE, step=1.0, format="%.2f")
        protected_total = salary + protected + commitments + reserve
        right.metric("Available for new projects", f"{max(0.0, total - protected_total):,.2f} cr")
        if total < protected_total:
            st.error(f"Protected costs exceed this budget by {protected_total - total:,.2f} cr.")

        st.subheader("B. Local needs and reusable stock")
        st.caption("Capacity means safe functional places in this example. Demand is eligible local demand.")
        left, middle, right = st.columns(3)
        rural_demand = left.number_input("Rural places needed", min_value=1,
                                        value=int(source["rural_demand"]), step=1)
        rural_seats = middle.number_input("Rural safe seats", min_value=0,
                                         value=int(source["rural_seats"]), step=1)
        stock = right.number_input("Reusable readers available", min_value=0,
                                   value=int(source["stock"]), step=1)
        left, middle, right = st.columns(3)
        primary_proficiency = left.number_input("Primary proficiency · %", min_value=0,
                                                max_value=100, value=int(source["primary_proficiency"]), step=1)
        secondary_delivered = middle.number_input("Secondary practical hours delivered", min_value=0,
                                                  value=int(source["secondary_practical"][0]), step=1)
        secondary_scheduled = right.number_input("Secondary practical hours scheduled", min_value=1,
                                                 value=int(source["secondary_practical"][1]), step=1)
        safety_defect = st.checkbox("A safety defect needs repair", value=source["safety_defect"])

        with st.expander("More local need inputs"):
            left, middle = st.columns(2)
            urban_demand = left.number_input("Urban places needed", min_value=1,
                                             value=int(source["urban_demand"]), step=1)
            urban_seats = middle.number_input("Urban safe seats", min_value=0,
                                              value=int(source["urban_seats"]), step=1)
            retention = _whole("Secondary retention · %", source["retention_pct"], maximum=100)
            secondary_lab_repair = st.checkbox("Secondary lab is repairable", value=source["secondary_lab_repair"])
            college_gap = st.checkbox("College has an unmet lab access need",
                                      value=source["college_lab_access_gap"])
            college_practical = _pair("College practical hours", source["college_practical"])
            tvet_practical = _pair("TVET practical hours", source["tvet_practical"])
            left, middle = st.columns(2)
            research_spend = left.number_input("Current university research spend · crore BDT",
                                              min_value=0, value=int(source["research_spend"]), step=1)
            university_spend = middle.number_input("University total spend · crore BDT",
                                                  min_value=1, value=int(source["university_spend"]), step=1)
            research_ready = st.checkbox("Research grant delivery is ready", value=source["research_ready"])
            industry_ready = st.checkbox("Industry partner is ready", value=source["industry_partner_ready"])
            industry_joint = _pair("Industry projects", source["industry_joint"],
                                   first_label="Joint", second_label="Total")
            sustainability = st.checkbox("Sustainability learning materials are needed",
                                         value=source["sustainability_gap"])

        with st.expander("Funding rules and project choice"):
            st.caption("Minimum project spending by education level. Higher education also has a cap.")
            a, b, c = st.columns(3)
            with a:
                primary_floor = _number("Primary minimum · cr", floors["primary"] / CRORE)
            secondary_floor = b.number_input("Secondary minimum · cr", min_value=0.0,
                                             value=floors["secondary"] / CRORE, step=1.0, format="%.2f")
            college_floor = c.number_input("College minimum · cr", min_value=0.0,
                                           value=floors["college"] / CRORE, step=1.0, format="%.2f")
            a, b, c = st.columns(3)
            tvet_floor = a.number_input("TVET minimum · cr", min_value=0.0,
                                       value=floors["tvet"] / CRORE, step=1.0, format="%.2f")
            higher_floor = b.number_input("Higher education minimum · cr", min_value=0.0,
                                          value=floors["higher"] / CRORE, step=1.0, format="%.2f")
            higher_cap = c.number_input("Higher education maximum · cr", min_value=0.0,
                                        value=caps["higher"] / CRORE, step=1.0, format="%.2f")
            replacement = st.checkbox("Require secondary lab replacement instead of repair",
                                      value="A14" in run["force"])

        with st.expander("Optional: edit project cost estimates"):
            st.caption("These are fictional one-time project costs. Change a cost to see a new allocation; salary stays protected.")
            cost_rows = pd.DataFrame([
                {"ID": project["id"], "Project": project["name"],
                 "Level": project["level"].title(), "Cost (cr)": project["cost"] / CRORE}
                for project in run["problem"]["projects"]
            ])
            edited_costs = st.data_editor(
                cost_rows, hide_index=True, num_rows="fixed",
                disabled=["ID", "Project", "Level"], width="stretch",
                column_config={"Cost (cr)": st.column_config.NumberColumn(
                    "Cost (cr)", min_value=0.01, step=0.01, format="%.2f")},
            )

        submitted = st.form_submit_button("Calculate allocation →", type="primary", width="stretch")
    if submitted:
        problems = []
        if total < protected_total:
            problems.append("Total budget must cover salary, protected costs, commitments and reserve.")
        if secondary_delivered > secondary_scheduled:
            problems.append("Secondary practical hours delivered cannot exceed scheduled hours.")
        for label, pair in (("College practical hours", college_practical),
                            ("TVET practical hours", tvet_practical),
                            ("Industry joint projects", industry_joint)):
            if pair[0] > pair[1]:
                problems.append(f"{label}: the first count cannot exceed the total.")
        if higher_cap < higher_floor:
            problems.append("Higher education maximum must cover its minimum.")
        cost_overrides = {}
        for row in edited_costs.to_dict("records"):
            try:
                amount = Decimal(str(row["Cost (cr)"])) * CRORE
                if not amount.is_finite() or amount <= 0 or amount != amount.to_integral_value():
                    raise ValueError
                cost_overrides[row["ID"]] = {"cost": int(amount)}
            except (InvalidOperation, ValueError, TypeError):
                problems.append(f"{row['ID']}: enter a positive project cost in crore BDT.")
        if problems:
            for problem in problems:
                st.error(problem)
            return
        local = {**BASE,
                 "rural_demand": rural_demand, "rural_seats": rural_seats,
                 "urban_demand": urban_demand, "urban_seats": urban_seats,
                 "stock": stock, "primary_proficiency": primary_proficiency,
                 "secondary_practical": (secondary_delivered, secondary_scheduled),
                 "safety_defect": safety_defect,
                 "retention_pct": retention, "secondary_lab_repair": secondary_lab_repair,
                 "college_lab_access_gap": college_gap, "college_practical": college_practical,
                 "tvet_practical": tvet_practical, "research_spend": research_spend,
                 "university_spend": university_spend, "research_ready": research_ready,
                 "industry_partner_ready": industry_ready, "industry_joint": industry_joint,
                 "sustainability_gap": sustainability}
        rules = {"primary": primary_floor, "secondary": secondary_floor,
                 "college": college_floor, "tvet": tvet_floor, "higher": higher_floor}
        try:
            services.solve_plan(
                local_inputs=local, total_crore=total, salary_crore=salary,
                protected_crore=protected, commitments_crore=commitments,
                reserve_crore=reserve, floors=rules, caps={"higher": higher_cap},
                force_replacement=replacement,
                project_overrides=cost_overrides,
            )
        except ValueError as error:
            st.error(f"Check the planning inputs: {error}")
            return
        context["navigate_to"] = "Budget distribution"
        st.rerun()
    st.caption("All planning inputs are fictional. Source data and the historical models are shown under Data & methods.")


def _budget_chart(lines):
    rows = [{**row, "Group": "Total budget"} for row in lines if row["BDT"] > 0]
    colors = ["#24547b", "#4d7895", "#7796a7", "#a5b5bd", "#0f8b77", "#d8b56a"]
    chart = alt.Chart(alt.Data(values=rows)).mark_bar(size=48).encode(
        x=alt.X("Crore BDT:Q", stack="zero", title="Crore BDT"),
        y=alt.Y("Group:N", axis=None),
        color=alt.Color("Item:N", scale=alt.Scale(
            domain=[row["Item"] for row in lines], range=colors), title=None),
        order=alt.Order("Order:Q"),
        tooltip=["Item:N", alt.Tooltip("Crore BDT:Q", format=".2f"),
                 alt.Tooltip("Share of total (%):Q", format=".2f")],
    ).properties(height=125)
    st.altair_chart(chart, width="stretch")


def _summary(run):
    budget = run["problem"]["budget"]
    result = run["result"]
    st.subheader("Every taka accounted for")
    a, b, c, d = st.columns(4)
    a.metric("Total budget", _cr(budget["total"]))
    b.metric("Protected costs", _cr(budget["salary"] + budget["protected"] +
                                    budget["commitments"] + budget["reserve"]))
    c.metric("Selected projects", _cr(result["spent"]))
    d.metric("Unallocated", _cr(result["unallocated"]))
    st.caption("Total = salary + other protected costs + commitments + reserve + selected projects + unallocated.")


def _brief(run, lines, levels, projects):
    result = run["result"]
    origin = ("self-reported Bangladesh scenario" if run.get("scenario_origin") == "USER_ENTERED"
              else "fictional V4 reference case")
    rows = [
        "# EduMesh AI · Planning summary",
        "",
        f"**Scope:** {origin}, {run['problem'].get('fiscal_year', 'UNKNOWN')}, BDT. Human review is required.",
        f"**Input hash:** `{result['input_hash']}`",
        f"**Registry snapshot:** `{run.get('registry_snapshot_id', 'reference example')}`",
        f"**Chosen option:** {run.get('option_label', 'Recommended plan')}",
        f"**Option ID:** {run.get('option_id', result['input_hash'][:12])}",
        f"**Selected institutions:** {', '.join(run.get('selected_institution_ids', [])) or 'reference case'}",
        f"**Solver:** {result['status']}; independent constraint check: {'passed' if result['verified'] else 'failed'}.",
        "",
        "## Complete budget distribution",
        "",
        "| Item | Crore BDT | Share of total |",
        "| --- | ---: | ---: |",
    ]
    rows.extend(f"| {line['Item']} | {line['Crore BDT']:.2f} | {line['Share of total (%)']:.2f}% |"
                for line in lines)
    rows.extend([
        f"| **Total budget** | **{run['problem']['budget']['total'] / CRORE:.2f}** | **100%** |",
        "", "## Selected project funding by level", "",
        "| Education level | Projects | Crore BDT |", "| --- | ---: | ---: |",
    ])
    rows.extend(f"| {line['Education level']} | {line['Projects']} | {line['Crore BDT']:.2f} |"
                for line in levels)
    rows.extend(["", "## Selected projects", "",
                 "| Project | Level | Crore BDT | Policy points |",
                 "| --- | --- | ---: | ---: |"])
    rows.extend(f"| {row['ID']} · {row['Project']} | {row['Level']} | {row['Crore BDT']:.2f} | {row['Policy points']} |"
                for row in projects)
    rows.extend(["", f"**Total policy points:** {result['points']}.",
                 "Policy points are priority rubric scores, not predicted learning gains.",
                 "Salary, safe seats, facility inspection, research spending and reader stock came from the selected registry where available.",
                 "Supplemental learning and readiness values are scenario assumptions; review them before any real decision.",
                 "This scenario allocation does not authorize spending."])
    return "\n".join(rows) + "\n"


def distribution(services, context):
    base_run = context.get("custom_scenario")
    scope_run = base_run or _current(services, context)
    is_reference = context.get("planning_preview_scenario", "baseline") == "baseline"
    st.caption("BUDGET RECOMMENDATION · " +
               ("SELF-REPORTED SCENARIO" if scope_run.get("scenario_origin") == "USER_ENTERED" else "SIMULATED SAMPLE"))
    st.header("Your budget options")
    st.caption("Reference case" if is_reference else
               f"Based on {len(scope_run.get('selected_institution_ids', []))} selected institutions · FY {scope_run['problem'].get('fiscal_year', 'UNKNOWN')} · BDT crore")
    if base_run and base_run.get("result", {}).get("verified"):
        alternatives = base_run.get("alternatives", [])
        if alternatives:
            names = ["Recommended plan", *[f"Alternative {index}: {item['label']}"
                                           for index, item in enumerate(alternatives, 1)]]
            recommended = base_run["result"]
            st.success(f"Recommended: {len(recommended['selected'])} projects, "
                       f"{_cr(recommended['spent'])} invested and {_cr(recommended['unallocated'])} left available. "
                       "This has the highest policy score under the current rules.")
            st.subheader("Three other ways to use the same budget")
            st.caption("Each alternative is re-solved after requiring or removing one project. Fewer options appear if no other distinct feasible plans exist.")
            project_names = {row["id"]: row["name"] for row in base_run["problem"]["projects"]}
            def changed_projects(index):
                if index == 0:
                    return "Highest priority score"
                option = alternatives[index - 1]
                changes = []
                if option["added"]:
                    changes.append("Adds " + ", ".join(project_names[pid] for pid in option["added"]))
                if option["removed"]:
                    changes.append("Removes " + ", ".join(project_names[pid] for pid in option["removed"]))
                return "; ".join(changes)
            for column, (index, option) in zip(st.columns(len(alternatives)), enumerate(alternatives, 1)):
                with column, st.container(border=True):
                    st.markdown(f"**Alternative {index}**")
                    st.write(option["label"])
                    st.metric("Priority points", option["result"]["points"],
                              delta=option["result"]["points"] - recommended["points"])
                    st.caption(f"Project spending: {_cr(option['result']['spent'])} · "
                               f"Unallocated: {_cr(option['result']['unallocated'])}")
                    st.caption(changed_projects(index))
            choice = st.selectbox("Choose a plan to inspect", list(range(len(names))),
                                  index=context.get("chosen_plan", 0),
                                  format_func=lambda index: names[index],
                                  key=f"plan_option_{base_run['result']['input_hash'][:12]}")
            context["chosen_plan"] = choice
            st.caption("All options use the same budget and institutions. Priority points describe policy preferences, not predicted learning gains.")
    run = _current(services, context)
    result = run["result"]
    if result["selected"] is None or not result.get("verified"):
        if result["status"] == "PROTECTED_BUDGET_SHORTFALL":
            st.error(f"Protected costs exceed the total by {_cr(result['shortfall'])}. No projects can be funded.")
        else:
            st.error(f"No valid allocation meets the entered rules ({result['status']}). Adjust the budget or funding rules.")
        st.button("Edit inputs", on_click=_next, args=(context, "Plan a Budget"))
        return
    status = ("Optimal under its stated rules" if result["status"] == "OPTIMAL"
              else "Feasible under its stated rules")
    st.info(f"Viewing {run.get('option_label', 'Recommended plan')}: {status.lower()}. "
            f"{len(result['selected'])} projects receive {_cr(result['spent'])}; "
            f"{_cr(result['unallocated'])} stays unallocated.")
    if run.get("missing_evidence"):
        st.info(f"{len(run['missing_evidence'])} evidence item(s) need checking. Affected projects were not recommended.")
    _summary(run)
    lines = budget_distribution(run)
    _budget_chart(lines)
    st.dataframe([{key: value for key, value in row.items() if key not in ("BDT", "Order")}
                  for row in lines], hide_index=True, width="stretch")
    st.success(f"The six lines add to {_cr(run['problem']['budget']['total'])}. "
               "Salary and protected costs were held outside the project allocation.")

    st.subheader("Project funding by education level")
    by_level = level_distribution(run)
    st.bar_chart(by_level, x="Education level", y="Crore BDT", horizontal=True)
    st.dataframe(by_level, hide_index=True, width="stretch")
    with st.expander("Project funding by purpose"):
        st.dataframe(category_distribution(run), hide_index=True, width="stretch")
    st.subheader("What receives funding")
    projects = selected_projects(run)
    if projects:
        st.dataframe(projects, hide_index=True, width="stretch")
    else:
        st.info("No project is selected; available funds remain unallocated.")
    deferred = [row for row in run["problem"]["projects"] if row["id"] not in result["selected"]]
    with st.expander(f"What was not funded · {len(deferred)} options"):
        st.dataframe([
            {"Project": row["name"], "Cost · cr": row["cost"] / CRORE,
             "Status": "Needs evidence" if row["eligibility_status"] == "NEEDS_VERIFICATION"
                       else "Not eligible" if not row["eligible"] else "Not selected under these rules",
             "Reason to inspect": row["reason"]}
            for row in deferred
        ], hide_index=True, width="stretch")
    with st.expander("How was this recommendation calculated?"):
        st.write(f"{result['points']} policy priority points. Solver status: {result['status']}; independent constraint check passed.")
        st.caption(f"Registry version: {run.get('registry_snapshot_id', 'reference')} · exact input: {result['input_hash'][:12]}")
        st.caption("Policy points express stated priorities, not predicted learning gains. Candidate actions and costs are illustrative until locally reviewed.")
    with st.expander("Compare the historical country context"):
        world_view.render_comparison(services, key="allocation_country_comparison")
        st.caption("The optimizer uses your local institutions, project costs, protected funding and policy scores. Country comparisons offer context; they do not validate a local project or predict its impact.")
    st.download_button("Download one-page plan summary", _brief(run, lines, by_level, projects),
                       file_name="edumesh-plan-summary.md", mime="text/markdown")
    left, right = st.columns(2)
    left.button("Change inputs", on_click=_next, args=(context, "Plan a Budget"))
    right.button("Explain the choices →", type="primary", on_click=_next,
                 args=(context, "Explain & Compare"))


def explain(services, context):
    run = _current(services, context)
    result = run["result"]
    st.caption("EXPLAIN & COMPARE · EXACT CURRENT INPUTS")
    st.header("Why this plan, and what could change?")
    if result["selected"] is None or not result.get("verified"):
        st.warning("A feasible verified allocation is needed for a trade-off explanation.")
        st.button("Edit inputs", on_click=_next, args=(context, "Plan a Budget"))
        return
    if run.get("option_label"):
        st.info(f"You are inspecting {run['option_label']}. This option changes one project requirement while keeping the same budget and institution records.")
    previous = context.get("comparison_run")
    comparable = (previous and previous.get("registry_snapshot_id") == run.get("registry_snapshot_id")
                  and previous.get("selected_institution_ids") == run.get("selected_institution_ids")
                  and previous["result"].get("verified"))
    names = {row["id"]: row["name"] for row in run["problem"]["projects"]}
    if comparable:
        before, after = set(previous["result"]["selected"]), set(result["selected"])
        a, b, c = st.columns(3)
        a.metric("Policy points", result["points"], delta=result["points"] - previous["result"]["points"])
        b.metric("Project spending", _cr(result["spent"]),
                 delta=f"{(result['spent'] - previous['result']['spent']) / CRORE:+.2f} cr")
        c.metric("Unallocated", _cr(result["unallocated"]),
                 delta=f"{(result['unallocated'] - previous['result']['unallocated']) / CRORE:+.2f} cr")
        st.write("**Added:** " + (", ".join(names[key] for key in sorted(after - before)) or "None"))
        st.write("**Removed:** " + (", ".join(names[key] for key in sorted(before - after)) or "None"))
        st.caption("Compared with the previous verified solve for the same institution snapshot and selection.")
    else:
        st.info("Generate another plan with this same institution selection to compare scenarios. Project-level alternatives are available below.")
    st.subheader("Inspect one project")
    options = {f"{row['id']} · {row['name']}": row for row in run["problem"]["projects"]}
    chosen = st.selectbox("Project", list(options), index=1)
    project = options[chosen]
    picked = project["id"] in result["selected"]
    a, b, c = st.columns(3)
    a.metric("Decision", "Selected" if picked else "Not selected")
    b.metric("Cost", _cr(project["cost"]))
    c.metric("Policy points", project["points"])
    st.write(f"**Local evidence:** {project['reason'].capitalize()}.")
    st.subheader("What contributed to its priority score?")
    factors = ("Need", "Equity", "Use of existing resources", "Ready to deliver", "Evidence quality")
    st.bar_chart(pd.DataFrame({"Factor": factors, "Points": project["components"]}),
                 x="Factor", y="Points", horizontal=True)
    st.caption("These are transparent policy preference points out of 30, not a prediction of learning improvement.")
    with st.expander("Evidence and scoring details"):
        st.write(f"Eligibility: {project['eligibility_status']}")
        st.write("Evidence IDs: " + ", ".join(project["evidence_ids"]))
        st.write("Maximum points: need 10, equity 6, resource use 5, readiness 5, evidence 4.")
    alternative = services.explain_project(context.get("planning_preview_scenario", "baseline"), project["id"])
    if alternative["status"] == "COMPUTED":
        st.markdown("**What if we make the opposite choice?**")
        st.table([
            {"Plan": "Current", "Policy points": alternative["portfolio_points"],
             "Project spending": _cr(alternative["portfolio_spend_bdt"])},
            {"Plan": "Alternative", "Policy points": alternative["alternative_points"],
             "Project spending": _cr(alternative["alternative_spend_bdt"])},
        ])
        st.write("**Projects added:** " + (", ".join(names[key] for key in alternative["added"]) or "None"))
        st.write("**Projects removed:** " + (", ".join(names[key] for key in alternative["removed"]) or "None"))
        st.caption(alternative["limitations"])
    else:
        st.info(alternative["reason"])
    st.subheader("Take the plan to a review")
    st.write("The plan shows inputs, spending and trade-offs. A human reviewer can record a review; this does not approve expenditure.")
    st.button("See full budget again", on_click=_next, args=(context, "Recommended Allocation"))


PAGES = {
    "Start here": start,
    "Plan inputs": inputs,
    "Budget distribution": distribution,
    "Explain choices": explain,
}
