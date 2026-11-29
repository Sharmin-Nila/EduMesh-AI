"""A2 country diagnosis, plus A7 forecast, robustness and panel views (UI A)."""

import plotly.graph_objects as go
import streamlit as st

from .efficiency import (
    FLAGS,
    card_grid,
    fetch,
    format_value,
    mark_unknown,
    provenance,
    show_chart,
)

COUNTRIES = {"BGD": "Bangladesh", "NER": "Niger"}


def _benchmark(profiles):
    first = profiles[0]
    benchmark = first["benchmark"]
    st.subheader("Learning-conversion gap")
    cohort = benchmark["cohort"]
    for column, (label, value) in zip(st.columns(5), [
        ("Fit observations", cohort["observations"]),
        ("R² (in sample)", cohort["r_squared"]),
        ("Profiles", cohort["profiles"]),
        ("Complete", cohort["complete"]),
        ("Transition unknown", cohort["transition_unknown"]),
    ]):
        column.metric(label, "UNKNOWN" if value is None else value)

    figure = go.Figure(go.Scatter(
        x=[p[0] for p in benchmark["line"]], y=[p[1] for p in benchmark["line"]],
        mode="lines", name="Regression benchmark", line={"dash": "dash"},
    ))
    for profile, symbol in zip(profiles, ("circle", "diamond", "square", "x")):
        point = profile["benchmark_point"]
        if None in point.values():
            st.info(f"{profile['name']} cannot be placed on the chart: a value is unknown.")
            continue
        figure.add_scatter(
            x=[point["ner"], point["ner"]], y=[point["expected"], point["lays"]],
            mode="lines+markers+text", name=f"{profile['name']} and residual",
            marker={"symbol": ["line-ew-open", symbol], "size": 12},
            text=["", f"{profile['name']} {point['residual']:+.2f}"],
            textposition="middle right",
        )
    figure.update_layout(
        xaxis_title="Mean secondary net enrolment (%)",
        yaxis_title="Learning-adjusted years of schooling",
    )
    show_chart(figure, first, "Selected countries and fitted historical benchmark",
               sources=benchmark["source_refs"], period=benchmark["period"],
               data_status=benchmark["data_status"])
    st.caption(
        "The gap is a relative benchmark from a regression. It is not money lost "
        "or proof of cause."
    )


def _flags(profiles):
    st.subheader("Four screening flags")
    st.dataframe(
        [{
            "Country": profile["name"],
            "Flag": flag["name"],
            "State": FLAGS.get(flag["state"], flag["state"]),
            "Value": format_value(flag["value"], flag["unit"]),
            "Year": str(flag["year"] or "UNKNOWN"),
            "Threshold (illustrative)": flag["threshold"],
            "Note": flag["note"],
        } for profile in profiles for flag in profile["flags"]],
        hide_index=True,
    )
    provenance(profiles[0], scope="National screening, not local need", period="see table")


def _gender(profiles):
    st.subheader("Secondary gender gap")
    gaps = [(p["name"], p["gender_gap"]) for p in profiles]
    figure = go.Figure(go.Bar(
        y=[name for name, _ in gaps], x=[g["value"] for _, g in gaps], orientation="h",
        text=["UNKNOWN" if g["value"] is None else f"{g['value']:+.1f} pp ({g['year']})"
              for _, g in gaps],
    ))
    figure.add_vline(x=0)
    figure.update_layout(
        xaxis_title="Female minus male net enrolment (percentage points): "
                    "← girls behind · boys behind →")
    show_chart(figure, profiles[0], "Secondary level",
               period=", ".join(f"{n} {g['year'] or 'UNKNOWN'}" for n, g in gaps))


def _transition(profiles):
    st.subheader("Primary and secondary enrolment")
    for column, profile in zip(st.columns(len(profiles)), profiles):
        with column:
            rows = profile["enrolment"]
            levels = [row["level"] for row in rows]
            figure = go.Figure()
            for sex, pattern in (("female", ""), ("male", "/")):
                figure.add_bar(
                    name=sex.title(), x=levels, y=[row[sex] for row in rows],
                    marker_pattern_shape=pattern,
                    text=["" if row[sex] is None else f"{row[sex]:.1f}%" for row in rows],
                )
            figure.update_layout(
                title=profile["name"], barmode="group",
                yaxis={"title": "Net enrolment (%)", "range": [0, 100]},
            )
            mark_unknown(figure, [r["level"] for r in rows
                                  if r["female"] is None and r["male"] is None])
            show_chart(figure, profile, profile["name"],
                       period=", ".join(f"{r['level']} {r['year'] or 'UNKNOWN'}" for r in rows))


def _comparison(services, context):
    default = list(COUNTRIES)
    picked = st.multiselect("Countries", default, default=default,
                            format_func=COUNTRIES.get, key="diagnosis_countries")
    if not picked:
        st.info("Select at least one country.")
        return
    profiles = []
    for code in picked:
        profile = fetch(f"{COUNTRIES[code]} profile",
                        lambda code=code: services.country_profile(code))
        if profile is not None:
            profiles.append(profile)
    if not profiles:
        return
    for column, profile in zip(st.columns(len(profiles)), profiles):
        with column:
            st.subheader(profile["name"])
            card_grid(profile["metrics"], profile, per_row=1)
    _benchmark(profiles)
    _flags(profiles)
    _gender(profiles)
    _transition(profiles)


def _forecast(result):
    forecast = result["forecast"]
    if forecast["status"] == "UNAVAILABLE":
        st.info(f"Unavailable. {forecast['reason']}")
        return
    st.warning(forecast["note"])
    errors = forecast["errors"]
    figure = go.Figure(go.Bar(
        x=[e["model"] for e in errors], y=[e["mae_pp"] for e in errors],
        text=[f"{e['mae_pp']:.3f}" for e in errors],
    ))
    figure.update_layout(yaxis_title="Mean absolute error (percentage points); lower is better")
    show_chart(figure, result, forecast["scope"], period=forecast["period"],
               data_status=forecast["data_status"], sources=forecast["source_refs"])
    st.write(f"Test cases: {forecast['test_rows']} from {forecast['test_countries']} countries.")
    st.caption("A lower average error does not mean every country benefits. "
               "These old observations do not support a current forecast.")


def _robustness(result):
    robustness = result["robustness"]
    if robustness["status"] == "UNAVAILABLE":
        st.info(f"Unavailable. {robustness['reason']}")
        return
    st.warning(robustness["note"])
    st.dataframe(robustness["variants"], hide_index=True)
    provenance(result, scope="Learning gap benchmark", period=robustness["period"],
               data_status=robustness["data_status"], sources=robustness["source_refs"])


def render(services, context):
    st.header("Country diagnosis")
    comparison, forecast_tab, robustness_tab, panel_tab = st.tabs(
        ["Country comparison", "Forecast", "Robustness", "Panel models"])
    with comparison:
        _comparison(services, context)

    model_tabs = (forecast_tab, robustness_tab, panel_tab)
    with forecast_tab:
        result = fetch("model results", services.model_results)
    if result is None:
        for tab in model_tabs[1:]:
            tab.info("Model results are unavailable.")
        return
    with forecast_tab:
        _forecast(result)
    with robustness_tab:
        _robustness(result)
    with panel_tab:
        panel = result["panel"]
        if panel["status"] == "UNAVAILABLE":
            st.info(f"Unavailable. {panel['reason']}")
        else:
            st.dataframe(panel["rows"], hide_index=True)
            provenance(result)
