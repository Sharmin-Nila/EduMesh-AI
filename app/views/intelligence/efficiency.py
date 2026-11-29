"""A5 efficiency screen, plus the A7 metric library and peer efficiency (UI A).

The display helpers shared by the UI A views live here until Member 1 delivers
app/components/. They only format what a service returns; no view calculates a
metric, a flag or a model result.
"""

from decimal import Decimal

import plotly.graph_objects as go
import streamlit as st

CRORE = 10_000_000
FLAGS = {
    "FLAGGED": "🚩 FLAGGED",
    "NOT_FLAGGED": "✅ NOT FLAGGED",
    "UNKNOWN": "❔ UNKNOWN",
}


# --- shared display helpers -------------------------------------------------

def _trim(number):
    return f"{number:,.2f}".rstrip("0").rstrip(".")


def format_value(value, unit):
    """Return display text. A missing value is UNKNOWN, never zero."""
    if value is None:
        return "UNKNOWN"
    if unit == "BDT":
        if abs(value) >= CRORE:
            return f"{_trim(Decimal(value) / CRORE)} crore BDT"
        return f"{_trim(value)} BDT"
    if unit == "persons" and abs(value) >= 1_000_000:
        return f"{_trim(value / 1_000_000)} million"
    number = _trim(value)
    if unit == "percent":
        return f"{number}%"
    if unit == "index":
        return f"{number} / 100"
    if unit == "times":
        return f"{number}×"
    return f"{number} {unit.replace('_', ' ')}"


def to_crore(value):
    """Integer BDT to crore for chart axes; missing stays missing."""
    return None if value is None else value / CRORE


def fetch(label, call):
    """Call a service. Return its result, or None after explaining why not."""
    try:
        with st.spinner(f"Loading {label}..."):
            result = call()
    except Exception as error:  # show the failure; never substitute other data
        st.error(f"Could not load {label}: {error}")
        return None
    if result.get("status") == "UNAVAILABLE":
        st.info(result.get("message", f"{label.capitalize()} is unavailable."))
        return None
    for warning in result.get("warnings", []):
        st.warning(warning)
    return result


def provenance(result, scope=None, period=None, sources=None, data_status=None):
    """Caption stating data mode, scope, status, period and source."""
    sources = sources or result.get("source_refs") or []
    parts = [result.get("data_mode", "UNKNOWN")]
    if scope:
        parts.append(f"Scope: {scope}")
    parts += [
        f"Data status: {data_status or result.get('data_status') or 'UNKNOWN'}",
        f"Period: {period or result.get('observation_period') or 'UNKNOWN'}",
        f"Source: {', '.join(sources) or 'none'}",
    ]
    st.caption(" · ".join(parts))


def show_chart(figure, result, scope, **details):
    figure.update_layout(legend_title_text="", margin={"t": 30})
    st.plotly_chart(figure)
    provenance(result, scope=scope, **details)


def mark_unknown(figure, categories, text="UNKNOWN"):
    """Label categories without a value so a gap does not read as zero."""
    for category in categories:
        figure.add_annotation(
            x=category, y=0, yref="paper", yanchor="bottom", yshift=40,
            showarrow=False, text=text,
        )


def metric_card(record, result):
    """Show one metric record. Record fields override the result's provenance."""
    name = record.get("name") or record["metric_id"]
    with st.container(border=True):
        st.metric(
            f"{name} ({record['metric_id']})",
            format_value(record["value"], record["unit"]),
        )
        provenance(
            result,
            period=record.get("observation_period"),
            sources=record.get("source_refs"),
            data_status=record["data_status"],
        )
        with st.expander("Evidence"):
            st.markdown(f"**Formula:** {record['formula']}")
            st.markdown("**Inputs**")
            for key, value in record["inputs"].items():
                shown = "UNKNOWN" if value is None else value
                st.markdown(f"- {key.replace('_', ' ')}: {shown}")
            st.markdown(f"**Threshold:** {record['threshold'] or 'not set'}")
            st.markdown(f"**Limitations:** {record['limitations']}")


def card_grid(records, result, per_row=3):
    if not records:
        st.info("No metrics are available here.")
        return
    for start in range(0, len(records), per_row):
        for column, record in zip(st.columns(per_row), records[start:start + per_row]):
            with column:
                metric_card(record, result)


# --- A5 and A7 screen -------------------------------------------------------

def _bars(categories, values, y_title, texts=None):
    figure = go.Figure(go.Bar(
        x=categories, y=values,
        text=texts or ["" if v is None else _trim(v) for v in values],
    ))
    figure.update_layout(yaxis_title=y_title)
    mark_unknown(figure, [c for c, v in zip(categories, values) if v is None])
    return figure


def _section(result, title, group):
    st.subheader(title)
    card_grid([m for m in result["metrics"] if m["group"] == group], result)


def _institution_efficiency(services, context):
    if not context.get("snapshot_id"):
        st.info("Load a demo case in Institution registry and validate it to inspect local metrics.")
        return
    result = fetch("efficiency metrics", lambda: services.diagnose(context["snapshot_id"]))
    if result is None:
        return
    if not result["metrics"]:
        st.info("No metrics are available for this snapshot.")
        return
    charts = result.get("charts", {})

    _section(result, "Infrastructure", "infrastructure")
    left, right = st.columns(2)
    if components := charts.get("iai_components"):
        with left:
            figure = _bars(
                [c["name"] for c in components], [c["score"] for c in components],
                "Normalised score (0–100)",
            )
            show_chart(figure, result, components[0]["scope"])
            st.caption("Weights: " + ", ".join(
                f"{c['name']} {c['weight']:.0%}" for c in components))
    if seats := charts.get("seats"):
        with right:
            figure = _bars(["Verified demand", "Safe seats"],
                           [seats["demand"], seats["safe_seats"]], "Learners or seats")
            show_chart(figure, result, seats["scope"])

    _section(result, "Capacity use", "capacity")
    if use := charts.get("capacity_use"):
        figure = _bars(["Used", "Unused"], [use["used_pct"], use["unused_pct"]],
                       "Share of available lab hours (%)")
        show_chart(figure, result, use["scope"])

    _section(result, "Learning", "learning")
    if years := charts.get("learning_years"):
        figure = _bars(["Expected years", "Learning-adjusted years"],
                       [years["expected"], years["adjusted"]], "Years of schooling")
        show_chart(figure, result, years["scope"])

    _section(result, "Practical instruction", "practical")
    if hours := charts.get("practical_hours"):
        figure = _bars(["Scheduled", "Delivered"],
                       [hours["scheduled"], hours["delivered"]], "Practical hours")
        show_chart(figure, result, hours["scope"])

    _section(result, "Staffing and retention", "workforce")

    st.subheader("Three separate loss measures")
    st.caption(
        "Each uses a different base. Do not add or average them, or read any of "
        "them as money lost."
    )
    card_grid([m for m in result["metrics"] if m["group"] == "loss"], result)


def _metric_library(services):
    result = fetch("metric library", services.metric_library)
    if result is None:
        return
    left, right = st.columns([2, 1])
    query = left.text_input("Search by ID, name or formula", key="library_search").strip().lower()
    screens = right.multiselect(
        "Shown on screen", sorted({m["screen"] for m in result["metrics"]}),
        key="library_screen", placeholder="All screens",
    )
    shown = [
        m for m in result["metrics"]
        if (not query or query in f"{m['metric_id']} {m['name']} {m['formula']}".lower())
        and (not screens or m["screen"] in screens)
    ]
    st.write(f"Showing {len(shown)} of {len(result['metrics'])} metrics.")
    if not shown:
        st.info("No metric matches this search.")
    for metric in shown:
        with st.expander(f"{metric['metric_id']} — {metric['name']}"):
            st.markdown(f"**Formula:** {metric['formula']}")
            st.markdown(f"**Unit:** {metric['unit']}")
            st.markdown(f"**Limitations:** {metric['limitations']}")
            st.markdown(f"**Shown on:** {metric['screen']}")
    provenance(result)


def _peer_efficiency(services):
    result = fetch("model results", services.model_results)
    if result is None:
        return
    panel = result["peer_efficiency"]
    if panel["status"] == "UNAVAILABLE":
        st.info(f"Unavailable. {panel['reason']}")
        return
    st.dataframe(panel["rows"], hide_index=True)
    st.caption("Relative benchmark among comparable units. Not an audited loss.")
    provenance(result)


def render(services, context):
    st.header("Infrastructure, learning and practical efficiency")
    efficiency_tab, library_tab, peer_tab = st.tabs(
        ["Institution efficiency", "Metric library", "Peer efficiency"])
    with efficiency_tab:
        _institution_efficiency(services, context)
    with library_tab:
        _metric_library(services)
    with peer_tab:
        _peer_efficiency(services)
