import streamlit as st

from ._display import project_table


def render(services, context):
    data = services.planning_fixture()
    current = data[context["planning_preview_scenario"]]
    unknown = {
        "id": "DEMO", "name": "Learning material request", "level": "primary",
        "cost": None, "points": None, "eligible": None,
    }
    catalogue = sorted(current["projects"], key=lambda project: -project["points"])
    st.dataframe(project_table([*catalogue, unknown], current["result"]["selected"]), hide_index=True)
    options = {p["id"]: p for p in [*catalogue, unknown]}
    project_id = st.selectbox(
        "Project evidence", options, index=list(options).index("A02"),
        format_func=lambda key: f"{key} · {options[key]['name']}",
    )
    project = options[project_id]
    if project["eligible"] is None:
        st.info("Unknown eligibility. An institution snapshot and needs evidence are required.")
    else:
        if project_id == "A02":
            st.write(f"Rural primary school group · {current['safe_seats']:,} safe seats / {current['demand']:,} places needed")
            st.write("Capacity meets demand." if not project["eligible"] else "The seat shortage supports reviewing expansion.")
        else:
            st.write(project["reason"].capitalize())
        st.caption(data["source"])
        st.caption("This fictional planning scope requires a complete verified registry before live institution links.")
        components = dict(zip(
            ["Need", "Equity", "Resource use", "Readiness", "Evidence"], project["components"],
        ))
        st.bar_chart({"Component": list(components), "Points": list(components.values())},
                     x="Points", y="Component")
        if project_id == "A11":
            st.write("SDG 12 delivery channel · Teacher-led lessons using reusable readers.")
    st.caption("Scores are policy rubric points out of 30.")

    names = {project["id"]: project["name"] for project in current["projects"]}
    rows = []
    for project_id, rule in data["project_rules"].items():
        for field, label in (
            ("requires_all", "Requires all"),
            ("requires_any", "Requires one of"),
            ("conflicts", "Conflicts with"),
        ):
            if field in rule:
                details = ", ".join(f"{other} · {names[other]}" for other in rule[field])
                rows.append({"Project": f"{project_id} · {names[project_id]}", "Rule": label, "Details": details})
        if "requirement" in rule:
            rows.append({"Project": f"{project_id} · {names[project_id]}", "Rule": "Required", "Details": rule["requirement"]})
    st.subheader("Project prerequisites and conflicts")
    st.table(rows)
