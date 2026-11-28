from collections import Counter

import altair as alt
import streamlit as st

from ._display import CRORE, crore, project_table


def render(services, context):
    data = services.planning_fixture()
    current = data[context["planning_preview_scenario"]]
    examples = data["portfolio_examples"]
    choice = st.selectbox(
        "Portfolio display example", ["Loaded scenario", *examples],
        help="Other choices demonstrate standalone mock result states.",
    )
    result = current["result"] if choice == "Loaded scenario" else examples[choice]
    if choice != "Loaded scenario":
        st.caption("Standalone mock result example.")
    st.caption(f"Reference solver status: {result['status']}")

    if result["selected"] is None:
        message = result.get("message", "The solver returned no portfolio.")
        if result["status"] == "INFEASIBLE":
            st.warning(message)
        else:
            st.error(message)
        return

    verification = result.get("verification", {})
    if verification.get("status") == "FAILED":
        st.error("Verification failed. This portfolio is blocked from review and approval.")
        for issue in verification["issues"]:
            st.write(issue)
        return

    st.caption("Independent verification is unavailable in this preview.")
    salary, spent, unallocated, score = st.columns(4)
    if "salary" in result:
        salary.metric("Protected salary", crore(result["salary"]))
    spent.metric("Allocated", crore(result["spent"]))
    unallocated.metric("Unallocated", crore(result["unallocated"]))
    score.metric("Policy points", result["points"])
    if not result["selected"]:
        st.info("This valid portfolio selects no projects. Available funds remain unallocated.")
        return
    baseline = data["baseline"]
    st.subheader("Allocation by education level")
    show_comparison(baseline["result"]["by_level"], result["by_level"], "Education level")
    st.subheader("Allocation by project category")
    show_comparison(category_totals(baseline), category_totals(current), "Project category")
    rows = project_table(current["projects"], result["selected"])
    statuses = st.multiselect(
        "Filter projects by status", ["Selected", "Deferred", "Ineligible"]
    )
    visible = [row for row in rows if not statuses or row["Status"] in statuses]
    if visible:
        st.dataframe(visible, hide_index=True)
    else:
        st.info("No projects match the selected statuses.")



def category_totals(portfolio):
    selected = set(portfolio["result"]["selected"])
    totals = Counter()
    for project in portfolio["projects"]:
        if project["id"] in selected:
            totals[project["category"]] += project["cost"]
    return totals


def show_comparison(baseline, loaded, label):
    rows = [
        {label: key.replace("_", " ").title(), "Portfolio": name, "Crore BDT": amounts.get(key, 0) / CRORE}
        for key in dict.fromkeys([*baseline, *loaded])
        for name, amounts in (("Baseline", baseline), ("Loaded scenario", loaded))
    ]
    st.altair_chart(
        alt.Chart(alt.Data(values=rows)).mark_bar().encode(
            y=alt.Y(f"{label}:N", sort=list(dict.fromkeys(row[label] for row in rows))),
            yOffset="Portfolio:N",
            x="Crore BDT:Q",
            color=alt.Color("Portfolio:N", title=None),
            tooltip=[f"{label}:N", "Portfolio:N", alt.Tooltip("Crore BDT:Q", format=".2f")],
        ).properties(height=max(180, 28 * (len(rows) // 2))),
        use_container_width=True,
    )
