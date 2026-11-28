import altair as alt
import streamlit as st

from ._display import crore


def show_budget(data, scenario):
    budget = dict(data["budget"])
    if scenario == "reduced":
        budget["Total"] = 95
    flexible = data[scenario]["result"]["flexible"]
    columns = st.columns(3)
    columns[0].metric("Total budget", f"{budget['Total']} cr")
    columns[1].metric("Protected salary", f"{budget['Salary']} cr")
    columns[2].metric("Available for projects", crore(flexible))
    st.table([{"Budget item": label, "Crore BDT": amount} for label, amount in budget.items()])
    st.subheader("Education level rules")
    st.table([
        {"Level": level.title(), "Minimum (cr)": floor, "Maximum (cr)": str(data["caps"].get(level, "—"))}
        for level, floor in data["floors"].items()
    ])


    st.subheader("Funding envelopes")
    fund = data["funding_envelope"]
    st.table([{"Fund": fund["name"], "Available": crore(flexible), "Scope": fund["restriction"]}])


def show_budget_sandbox(defaults):
    st.subheader("Draft budget")
    st.caption("Explore budget arithmetic independently of the reference portfolio.")
    inputs = {}
    for column, label in zip(st.columns(2), ("Total", "Other protected costs")):
        inputs[label] = column.number_input(
            label + " (crore BDT)", min_value=0.0,
            value=float(defaults[label]), step=1.0, format="%.2f",
        )
    for column, label in zip(st.columns(2), ("Commitments", "Reserve")):
        inputs[label] = column.number_input(
            label + " (crore BDT)", min_value=0.0,
            value=float(defaults[label]), step=1.0, format="%.2f",
        )
    # Hundredths of a crore are the input precision for this arithmetic preview.
    amounts = {label: round(value * 100) for label, value in inputs.items()}
    protected = defaults["Salary"] * 100 + sum(
        amounts[label] for label in ("Other protected costs", "Commitments", "Reserve")
    )
    available = amounts["Total"] - protected
    salary, room = st.columns(2)
    salary.metric("Locked draft salary", f"{defaults['Salary']} cr")
    if available < 0:
        room.metric("Protected funding shortfall", f"{-available / 100:,.2f} cr")
        st.error("The draft total cannot cover salaries and other protected costs.")
    else:
        room.metric("Draft funds available", f"{available / 100:,.2f} cr")

    deductions = {"Salary": defaults["Salary"] * 100, **amounts}
    total = deductions.pop("Total")
    running = total
    steps = [{"Step": "Total", "From": 0, "To": total / 100, "Kind": "Total"}]
    for label, deduction in deductions.items():
        steps.append({"Step": label, "From": running / 100,
                      "To": (running - deduction) / 100, "Kind": "Protected"})
        running -= deduction
    steps.append({"Step": "Balance", "From": 0, "To": available / 100, "Kind": "Balance"})
    st.altair_chart(alt.Chart(alt.Data(values=steps)).mark_bar().encode(
        x=alt.X("Step:N", sort=[row["Step"] for row in steps], title=None),
        y=alt.Y("From:Q", title="Crore BDT"),
        y2="To:Q",
        color=alt.Color("Kind:N", title=None),
        tooltip=["Step:N", "From:Q", "To:Q"],
    ), use_container_width=True)
    if st.button("Review mock budget", disabled=available < 0):
        st.success(f"Draft passes the protected-cost check. Available funds: {available / 100:,.2f} crore BDT.")


def render(services, context):
    data = services.planning_fixture()
    show_budget_sandbox(data["budget"])
    with st.expander("Loaded reference budget and rules"):
        show_budget(data, context["planning_preview_scenario"])
