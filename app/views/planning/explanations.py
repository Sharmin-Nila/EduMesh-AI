import streamlit as st

from ._display import CRORE, crore, project_table

COMPONENTS = ("Need", "Equity", "Resource use", "Readiness", "Evidence")


def render(services, context):
    data = services.planning_fixture()
    scenario = context["planning_preview_scenario"]
    current = data[scenario]
    if current["result"]["selected"] is None:
        st.warning(f"No portfolio to explain: {current['result']['status']}")
        return
    projects = {f"{p['id']} · {p['name']}": p for p in current["projects"]}
    choice = st.selectbox("Inspect a project", list(projects))
    project = projects[choice]
    selected = project["id"] in current["result"]["selected"]
    st.table(project_table([project], current["result"]["selected"]))
    reason = project["reason"].capitalize()
    if project["id"] == "A02" and not project["eligible"]:
        reason = f"Safe seats ({current['safe_seats']:,}) meet demand ({current['demand']:,})."
    elif project["id"] == "A12":
        reason = "Urban safe capacity meets demand in this scenario."
    st.subheader("Evidence and decision")
    st.write(reason)
    st.caption(f"Source: {data['source']} · {project['id']}")
    if not project["eligible"]:
        st.info("Current eligibility rules exclude this project.")
    elif selected:
        st.info("The verified solve included this eligible project.")
    elif project["id"] == "A14" and scenario == "baseline":
        st.info("The portfolio selects lab repair (A04), which conflicts with replacement. See the forced comparison below.")
    else:
        st.info("The optimizer selected a different combination of eligible projects. A project-specific trade-off requires a forced solve.")

    st.subheader("Policy rubric")
    st.bar_chart({"Component": list(COMPONENTS), "Points": project["components"]},
                 x="Points", y="Component")

    st.subheader("Constraint headroom")
    result = current["result"]
    floors = current.get("floors", data["floors"])
    caps = current.get("caps", data["caps"])
    st.table([
        {"Constraint": "Flexible budget", "Headroom": crore(result["unallocated"])},
        *({"Constraint": f"{level.title()} minimum", "Headroom": crore(result["by_level"][level] - floor * CRORE)}
          for level, floor in floors.items()),
        *({"Constraint": f"{level.title()} maximum", "Headroom": crore(cap * CRORE - result["by_level"][level])}
          for level, cap in caps.items()),
    ])

    st.subheader("Re-solved alternative")
    explanation = services.explain_project(scenario, project["id"])
    if explanation["status"] == "COMPUTED":
        st.table([
            {"Portfolio": "Current", "Policy points": explanation["portfolio_points"],
             "Allocated": crore(explanation["portfolio_spend_bdt"])},
            {"Portfolio": "Forced alternative", "Policy points": explanation["alternative_points"],
             "Allocated": crore(explanation["alternative_spend_bdt"])},
        ])
        st.metric("Opportunity cost (policy points)", explanation["opportunity_cost_points"])
        st.write("Added: " + (", ".join(explanation["added"]) or "None"))
        st.write("Removed: " + (", ".join(explanation["removed"]) or "None"))
        st.caption(explanation["limitations"])
    else:
        st.info(explanation["reason"])
