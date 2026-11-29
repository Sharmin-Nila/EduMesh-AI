"""Historical country context with an interactive globe and transparent comparison."""

import plotly.graph_objects as go
import streamlit as st

from edumesh.diagnose import country_profile


def _countries(services):
    return services.global_overview({})["countries"]


def render_globe(services):
    countries = _countries(services)
    figure = go.Figure(go.Choropleth(
        locations=[row["code"] for row in countries],
        z=[row["lays"] for row in countries],
        text=[row["name"] for row in countries],
        colorscale=[[0, "#B9D7E4"], [0.5, "#3995A9"], [1, "#153047"]],
        colorbar={"title": "Years", "thickness": 14},
        marker={"line": {"color": "#FFFFFF", "width": 0.5}},
        hovertemplate="%{text}<br>Learning-adjusted years: %{z:.2f}<br>2020 historical extract<extra></extra>",
    ))
    figure.update_geos(
        projection_type="orthographic",
        projection_rotation={"lon": 80, "lat": 15},
        showland=True, landcolor="#E5EDF0", showocean=True,
        oceancolor="#F4F7FA", showcountries=True, countrycolor="#CBD5DE",
        showcoastlines=False, bgcolor="#FFFFFF",
    )
    figure.update_layout(
        height=430, margin={"l": 0, "r": 0, "t": 0, "b": 0},
        paper_bgcolor="#FFFFFF", font={"color": "#153047"},
    )
    st.plotly_chart(figure, width="stretch")
    st.caption("18 countries with 2020 values in the supplied challenge extract. Unshaded places are not shown; this is historical context, not a forecast.")


def render_comparison(services, *, key):
    countries = _countries(services)
    names = {row["code"]: row["name"] for row in countries}
    defaults = [code for code in ("BGD", "NER", "IND", "FIN") if code in names]
    picked = st.multiselect(
        "Countries to compare", list(names), default=defaults,
        format_func=names.get, key=key,
        help="Choose countries to understand historical education patterns. This does not change the local budget optimizer.",
    )
    if not picked:
        st.info("Choose at least one country to see the historical comparison.")
        return
    rows = []
    for code in picked:
        profile = country_profile(code)
        rows.append({
            "Country": names[code],
            "Learning-adjusted years": round(profile["lays"], 2) if profile["lays"] is not None else None,
            "Learning year": profile["lays_year"] or "UNKNOWN",
            "Secondary enrolment (%)": round(profile["secondary_ner"], 1) if profile["secondary_ner"] is not None else None,
            "Enrolment year": profile["secondary_ner_year"] or "UNKNOWN",
            "Girls minus boys (pp)": round(profile["gender_gap_pp"], 1) if profile["gender_gap_pp"] is not None else None,
            "Gap vs historical benchmark (years)": round(profile["lcg_years"], 2) if profile["lcg_years"] is not None else None,
        })
    st.dataframe(rows, hide_index=True, width="stretch")
    st.caption("Sources: supplied learning-adjusted schooling and gender-enrolment extracts. Years and gaps differ by country; missing values remain unknown.")
