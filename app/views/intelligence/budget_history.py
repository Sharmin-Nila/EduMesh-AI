"""A4 budget history and investment (UI A)."""

import plotly.graph_objects as go
import streamlit as st

from .efficiency import card_grid, fetch, format_value, mark_unknown, show_chart, to_crore

LEVELS = ["all", "primary", "secondary", "college", "tvet", "higher"]
STAGES = (("approved", "Approved", ""), ("revised", "Revised", "/"), ("actual", "Actual", "x"))


def render(services, context):
    st.header("Budget history and investment")
    level = st.selectbox("Education level", LEVELS, format_func=str.title, key="budget_level")
    result = fetch("budget history",
                   lambda: services.budget_history({"education_level": level}))
    if result is None:
        return
    scope = result["scope"]
    years = result["years"]
    if not years:
        st.info("Budget history is missing for this selection.")
        return

    card_grid(result["metrics"], result, per_row=3)

    st.subheader("Approved, revised and actual")
    labels = [row["fiscal_year"] for row in years]
    figure = go.Figure()
    for field, name, pattern in STAGES:
        figure.add_bar(
            name=name, x=labels, y=[to_crore(row[field]) for row in years],
            marker_pattern_shape=pattern,
        )
    figure.update_layout(barmode="group", yaxis_title="Crore BDT")
    missing = [r["fiscal_year"] for r in years if r["revised"] is None or r["actual"] is None]
    mark_unknown(figure, missing, "Some stages<br>UNKNOWN")
    show_chart(figure, result, scope)
    st.dataframe(
        [{"Fiscal year": row["fiscal_year"],
          **{name: format_value(row[field], "BDT") for field, name, _ in STAGES}}
         for row in years],
        hide_index=True,
    )

    st.subheader("Actual spending by purpose")
    categories = result["categories"]
    if categories:
        figure = go.Figure()
        for index, name in enumerate(dict.fromkeys(c["category"] for c in categories)):
            rows = [c for c in categories if c["category"] == name]
            figure.add_bar(
                name=name, x=[c["fiscal_year"] for c in rows],
                y=[to_crore(c["actual"]) for c in rows],
                marker_pattern_shape=("", "/", "x", ".")[index // 10 % 4],
            )
        figure.update_layout(barmode="stack", yaxis_title="Crore BDT", height=520)
        show_chart(figure, result, scope, period=result["categories_period"])
        st.dataframe(
            [{"Purpose": c["category"], "Fiscal year": c["fiscal_year"],
              "Actual": format_value(c["actual"], "BDT")} for c in categories],
            hide_index=True,
        )
        st.caption("Capital or development spending is not assumed to be construction. "
                   "Lines that cannot be assigned stay Unclassified.")
    else:
        st.info("No classified spending is available.")

    st.subheader("Inflation-adjusted spending per learner")
    trend = result["real_spend"]
    if trend:
        labels = [row["fiscal_year"] for row in trend]
        figure = go.Figure(go.Scatter(
            x=labels, y=[row["per_learner_bdt"] for row in trend],
            mode="lines+markers", connectgaps=False, name="Per learner",
        ))
        figure.update_layout(yaxis={"title": "BDT per learner, constant prices",
                                    "rangemode": "tozero"},
                             xaxis={"type": "category"})
        mark_unknown(figure, [r["fiscal_year"] for r in trend if r["per_learner_bdt"] is None])
        show_chart(figure, result, f"{scope}; {result['price_base']}")
    else:
        st.info("No inflation-adjusted trend is available.")
