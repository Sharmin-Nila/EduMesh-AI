"""A6 research, industry and skills (UI A). University results only."""

import plotly.graph_objects as go
import streamlit as st

from .efficiency import card_grid, fetch, mark_unknown, show_chart, to_crore

SECTIONS = (
    ("funding", "Research allocation and execution"),
    ("outputs", "Outputs per real crore"),
    ("industry", "Industry collaboration and co-funding"),
    ("employment", "Graduate employment and tracer coverage"),
)


def _chart(result, chart):
    categories = [item["label"] for item in chart["items"]]
    values = [item["value"] for item in chart["items"]]
    if chart["unit"] == "BDT":
        values = [to_crore(v) for v in values]
    figure = go.Figure(go.Bar(
        x=categories, y=values, text=["" if v is None else f"{v:g}" for v in values]))
    figure.update_layout(
        title=chart["title"],
        yaxis_title="Crore BDT" if chart["unit"] == "BDT" else chart["unit"],
    )
    mark_unknown(figure, [c for c, v in zip(categories, values) if v is None])
    show_chart(figure, result, result["scope"])


def render(services, context):
    st.header("Research, industry and skills")
    st.caption("Higher education only. These results are not school learning outcomes.")
    if not context.get("snapshot_id"):
        st.info("Validate a demo institution registry case to inspect research metrics.")
        return
    result = fetch("research and skills",
                   lambda: services.research_skills(context["snapshot_id"]))
    if result is None:
        return
    if not result["metrics"]:
        st.info("No verified university records are available for this snapshot.")
        return
    for group, title in SECTIONS:
        st.subheader(title)
        card_grid([m for m in result["metrics"] if m["group"] == group], result)
        charts = [c for c in result["charts"] if c["group"] == group]
        if charts:
            for column, chart in zip(st.columns(len(charts)), charts):
                with column:
                    _chart(result, chart)
