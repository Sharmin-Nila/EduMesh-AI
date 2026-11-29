import streamlit as st

from ._display import CRORE, crore, project_table

COMPONENTS = ("Need", "Equity", "Resource use", "Readiness", "Evidence")


def render(services, context):
    data = services.planning_fixture()
    scenario = context["planning_preview_scenario"]
    current = data[scenario]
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
        st.info("The reference rules exclude this project.")
    elif selected:
        st.info("The reference solve included this eligible project.")
    elif project["id"] == "A14" and scenario == "baseline":
        st.info("The portfolio selects lab repair (A04), which conflicts with replacement. See the forced comparison below.")
    else:
        st.info("The optimizer selected a different combination of eligible projects. A project-specific trade-off requires a forced solve.")

    st.subheader("Policy rubric")
    st.bar_chart({"Component": list(COMPONENTS), "Points": project["components"]},
                 x="Points", y="Component")

    st.subheader("Constraint headroom")
    result = current["result"]
    st.table([
        {"Constraint": "Flexible budget", "Headroom": crore(result["unallocated"])},
        *({"Constraint": f"{level.title()} minimum", "Headroom": crore(result["by_level"][level] - floor * CRORE)}
          for level, floor in data["floors"].items()),
        *({"Constraint": f"{level.title()} maximum", "Headroom": crore(cap * CRORE - result["by_level"][level])}
          for level, cap in data["caps"].items()),
    ])

    st.subheader("Forced lab replacement comparison")
    st.caption("Uses the baseline inputs and the saved A14 counterfactual.")
    baseline = data["baseline"]["result"]
    forced = data["replacement"]["result"]
    st.table([
        {"Portfolio": label, "Status": item["status"], "Policy points": item["points"]}
        for label, item in (("Baseline", baseline), ("Require A14", forced))
    ])
    if baseline["status"] == forced["status"] == "OPTIMAL":
        st.metric("Opportunity cost (policy points)", baseline["points"] - forced["points"])
    names = {p["id"]: p["name"] for p in data["baseline"]["projects"]}
    before, after = set(baseline["selected"]), set(forced["selected"])
    st.write("Added: " + (", ".join(names[key] for key in sorted(after - before)) or "None"))
    st.write("Removed: " + (", ".join(names[key] for key in sorted(before - after)) or "None"))
