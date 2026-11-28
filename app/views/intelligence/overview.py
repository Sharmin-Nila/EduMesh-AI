"""A1 global overview and data readiness (UI A)."""

import plotly.graph_objects as go
import streamlit as st

from .efficiency import card_grid, fetch, provenance, show_chart


def render(services, context):
    st.header("Global overview and data readiness")
    result = fetch("global overview", lambda: services.global_overview({}))
    if result is None:
        return

    card_grid(result["metrics"], result, per_row=3)

    st.subheader("Children and youth out of school")
    trend = result["oos_trend"]
    if trend:
        years = [row["year"] for row in trend]
        low, high = min(years), max(years)
        start, end = (low, high) if low == high else st.slider(
            "Years", low, high, (low, high), key="overview_years")
        shown = [row for row in trend if start <= row["year"] <= end]
        figure = go.Figure(go.Scatter(
            x=[r["year"] for r in shown], y=[r["total"] for r in shown],
            mode="lines+markers", name="World",
        ))
        figure.update_layout(xaxis_title="Year", yaxis_title="Persons out of school")
        show_chart(figure, result, "World, primary and secondary school age",
                   period=f"{start}–{end}", sources=result["oos_sources"])
        st.caption("Counts show scale, not severity.")
    else:
        st.info("No out-of-school trend is available.")

    regions = result["regions"]
    if regions:
        names = [r["region"] for r in regions]
        picked = st.multiselect("Regions", names, key="overview_regions",
                                placeholder="All regions")
        shown = [r for r in regions if not picked or r["region"] in picked]
        figure = go.Figure(go.Bar(
            x=[r["total"] for r in shown], y=[r["region"] for r in shown],
            orientation="h", text=[f"{r['total']:,}" for r in shown],
        ))
        figure.update_layout(xaxis_title="Persons out of school",
                             yaxis={"autorange": "reversed"})
        show_chart(figure, result, "World Bank regions",
                   period=result["regions_period"], sources=result["oos_sources"])
    else:
        st.info("No regional totals are available.")

    st.subheader("Learning-adjusted years of schooling")
    countries = result["countries"]
    if countries:
        figure = go.Figure(go.Choropleth(
            locations=[c["code"] for c in countries], z=[c["lays"] for c in countries],
            text=[c["name"] for c in countries], colorbar_title="Years",
        ))
        figure.update_geos(showcountries=True, projection_type="natural earth")
        show_chart(figure, result, f"{len(countries)} selected countries; blank means not shown",
                   period=result["countries_period"], sources=result["lays_sources"])
        st.caption("The map outline needs an internet connection. The table has the same values.")
        st.dataframe(
            [{"Country": c["name"], "Code": c["code"], "LAYS (years)": c["lays"],
              "Year": c["year"]} for c in countries],
            hide_index=True,
        )
    else:
        st.info("No country values are available.")

    st.subheader("Data coverage")
    st.dataframe(result["coverage"], hide_index=True)
    provenance(result, scope="Challenge datasets", period="see table")
