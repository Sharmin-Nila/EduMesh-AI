import streamlit as st

from ._display import CRORE, crore

SCENARIOS = {
    "Baseline · 700 safe seats": "baseline",
    "Capacity improves · 1,050 safe seats": "capacity",
    "Require lab replacement": "replacement",
    "Reduce total budget to 95 crore": "reduced",
}


def render(services, context):
    data = services.planning_fixture()
    chosen = st.selectbox("Reference scenario", list(SCENARIOS))
    requested = SCENARIOS[chosen]
    preset = data[requested]
    budget = st.number_input("Scenario total (crore BDT)", min_value=0,
                             value=95 if requested == "reduced" else 100, key=f"{requested}-total")
    seats = st.number_input("Rural safe seats", min_value=0, value=preset["safe_seats"],
                            key=f"{requested}-seats")
    replacement = st.checkbox("Require lab replacement", value=requested == "replacement",
                              key=f"{requested}-replacement")
    minimum = st.number_input("Primary funding floor (crore BDT)", min_value=0,
                              value=data["floors"]["primary"], key=f"{requested}-floor")
    matching = next((
        key for key in SCENARIOS.values()
        if (budget, seats, replacement, minimum) == (
            95 if key == "reduced" else 100, data[key]["safe_seats"],
            key == "replacement", data["floors"]["primary"],
        )
    ), None)
    if st.button("Solve scenario", type="primary"):
        if matching is not None:
            context["planning_preview_scenario"] = matching
        else:
            services.solve_scenario(total_crore=budget, seats=seats,
                                    replacement=replacement, primary_floor=minimum)
        context["planning_preview_pending"] = False
        st.rerun()
    scenario = context.get("planning_preview_scenario", "baseline")
    context["planning_preview_scenario"] = scenario
    st.caption(f"Showing: {next((label for label, key in SCENARIOS.items() if key == scenario), 'Custom scenario')}")
    if scenario == "baseline":
        return
    current = data[scenario]
    result = current["result"]
    if result["selected"] is None:
        st.warning(f"No portfolio: {result['status']}. Protected shortfall or rules need review.")
        return
    baseline = data["baseline"]
    st.subheader("Compared with baseline")
    original = baseline["result"]
    comparison = [
        {"Item": label, "Baseline": crore(original[key]),
         "Scenario": crore(result[key]),
         "Change": f"{(result[key] - original[key]) / CRORE:+.2f} cr"}
        for label, key in (
            ("Protected salary", "salary"),
            ("Available for projects", "flexible"),
            ("Allocated", "spent"),
            ("Unallocated", "unallocated"),
        )
    ]
    st.table(comparison)
    deltas = {
        level.title(): (amount - original["by_level"].get(level, 0)) / CRORE
        for level, amount in result["by_level"].items()
    }
    st.bar_chart({"Level": list(deltas), "Change (crore BDT)": list(deltas.values())},
                 x="Level", y="Change (crore BDT)")
    previous = set(original["selected"])
    selected = set(result["selected"])
    names = {p["id"]: p["name"] for p in current["projects"]}
    added = ", ".join(names[pid] for pid in sorted(selected - previous)) or "None"
    removed = ", ".join(names[pid] for pid in sorted(previous - selected)) or "None"
    st.markdown(f"**Added:** {added}  \n**Removed:** {removed}")
