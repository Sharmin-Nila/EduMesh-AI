"""A3 institution registry (UI A).

The screen collects records and shows what the service returns. Validation,
shortages, needs and snapshots belong to the service. Values stay as text so
that nothing is converted or filled in before the service checks it.
"""

from copy import deepcopy

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .efficiency import FLAGS, provenance, show_chart

TABLES = {
    "institutions": "Institutions",
    "facilities": "Facilities and labs",
    "research": "Research",
    "assets": "Reusable assets",
}

CURRENT = "registry_current"  # latest table contents, kept across screens
BASE = "registry_base"  # what each table editor started from
RESULT = "registry_result"  # last validation and the records it checked


def _state():
    st.session_state.setdefault(CURRENT, {name: [] for name in TABLES})
    st.session_state.setdefault(BASE, {name: [] for name in TABLES})
    for name in TABLES:
        st.session_state.setdefault(f"registry_version_{name}", 0)


def _replace_table(name, records):
    st.session_state[CURRENT][name] = deepcopy(records)
    st.session_state[BASE][name] = deepcopy(records)
    st.session_state[f"registry_version_{name}"] += 1  # gives a fresh editor
    st.session_state.pop(RESULT, None)
    context = st.session_state.get("context")
    if context is not None:
        context["run_id"] = None
        context["registry_draft_changed"] = True


def load_draft(tables):
    """Replace all registry tables, for example with a demo case."""
    _state()
    for name in TABLES:
        _replace_table(name, tables.get(name, []))


def read_csv_upload(file, columns):
    """Return (records, None), or (None, message) if the file does not fit."""
    try:
        frame = pd.read_csv(file, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except Exception as error:
        return None, f"Could not read the file: {error}"
    if not isinstance(frame.index, pd.RangeIndex):
        return None, "Rows have more values than the header has columns."
    missing = [c for c in columns if c not in frame.columns]
    extra = [c for c in frame.columns if c not in columns]
    if missing or extra:
        parts = []
        if missing:
            parts.append(f"missing columns: {', '.join(missing)}")
        if extra:
            parts.append(f"unexpected columns: {', '.join(extra)}")
        return None, "Header does not match the template; " + "; ".join(parts) + "."
    return frame[columns].to_dict("records"), None


def safe_csv(rows):
    """CSV text with spreadsheet formula-like cells neutralised."""

    def clean(value):
        text = "" if value is None else str(value)
        return "'" + text if text.startswith(("=", "+", "-", "@")) else text

    return pd.DataFrame(
        [{key: clean(value) for key, value in row.items()} for row in rows]
    ).to_csv(index=False)


def _on_upload(name, columns, key):
    file = st.session_state[key]
    if file is None:
        return
    records, message = read_csv_upload(file, columns)
    st.session_state[f"registry_upload_error_{name}"] = message
    if message is None:
        _replace_table(name, records)


def _table_input(name, columns):
    st.download_button(
        "Download template",
        ",".join(columns) + "\n",
        file_name=f"{name}_TEMPLATE.csv",
        mime="text/csv",
        key=f"registry_template_{name}",
    )
    upload_key = f"registry_upload_{name}"
    st.file_uploader(
        "Upload CSV (replaces this table)",
        type="csv",
        key=upload_key,
        on_change=_on_upload,
        args=(name, columns, upload_key),
    )
    message = st.session_state.get(f"registry_upload_error_{name}")
    if message:
        st.error(f"Upload rejected. The table was not changed. {message}")

    editor_key = f"registry_editor_{name}_{st.session_state[f'registry_version_{name}']}"
    if editor_key not in st.session_state:  # new, or returning from another screen
        st.session_state[BASE][name] = deepcopy(st.session_state[CURRENT][name])
    config = {}
    if "locked_salary" in columns:
        config["locked_salary"] = st.column_config.TextColumn(
            "locked_salary (BDT)",
            help="Annual amount in whole BDT. 1 crore = 10,000,000 BDT.",
        )
    if "planning_role" in columns:
        config["planning_role"] = st.column_config.SelectboxColumn(
            "planning_role",
            help="Assign the institution's budget-planning role. Primary schools use rural_primary or urban_primary.",
            options=["", "rural_primary", "urban_primary", "secondary", "college", "tvet", "higher"],
        )
    edited = st.data_editor(
        pd.DataFrame(st.session_state[BASE][name], columns=columns, dtype="str"),
        key=editor_key,
        num_rows="dynamic",
        hide_index=True,
        column_config=config,
    )
    st.session_state[CURRENT][name] = edited.fillna("").to_dict("records")


def _capacity(result):
    rows = result.get("capacity", [])
    if not rows:
        st.info("The service returned no capacity results.")
        return

    st.subheader("Safe seats and verified demand")
    left, right = st.columns(2)
    levels = left.multiselect(
        "Education level", sorted({r["education_level"] for r in rows}),
        key="registry_filter_level", placeholder="All levels",
    )
    districts = right.multiselect(
        "District", sorted({r["district_code"] for r in rows}),
        key="registry_filter_district", placeholder="All districts",
    )
    shown = [
        r for r in rows
        if (not levels or r["education_level"] in levels)
        and (not districts or r["district_code"] in districts)
    ]
    if not shown:
        st.info("No institutions match these filters.")
        return

    ids = [r["institution_id"] for r in shown]
    figure = go.Figure()
    for field, label, pattern in (("demand", "Verified demand", ""),
                                  ("safe_seats", "Safe seats", "/")):
        values = [r[field] for r in shown]
        figure.add_bar(
            name=label, x=ids, y=values, marker_pattern_shape=pattern,
            text=["" if v is None else f"{v:,}" for v in values],
        )
    for row in shown:  # a missing bar must not look like zero
        missing = [label for field, label in (("demand", "Demand"), ("safe_seats", "Seats"))
                   if row[field] is None]
        if missing:
            figure.add_annotation(
                x=row["institution_id"], y=0, yref="paper", yanchor="bottom",
                yshift=40, showarrow=False,
                text="<br>".join(f"{label}: UNKNOWN" for label in missing),
            )
    figure.update_layout(
        barmode="group", xaxis_title="Institution", yaxis_title="Learners or seats",
    )
    statuses = ", ".join(sorted({r["data_status"] for r in shown}))
    show_chart(figure, result, "Institutions shown", data_status=statuses)

    def number(value):
        return "UNKNOWN" if value is None else f"{value:,}"

    st.dataframe(
        pd.DataFrame(
            [{
                "Institution": r["institution_id"],
                "Name": r["name"],
                "Level": r["education_level"],
                "District": r["district_code"],
                "Verified demand": number(r["demand"]),
                "Safe seats": number(r["safe_seats"]),
                "Seat shortage": number(r["shortage"]),
                "Capacity flag": FLAGS.get(r["flag"], r["flag"]),
                "Data status": r["data_status"],
            } for r in shown]
        ),
        hide_index=True,
    )

    needs = [n for n in result.get("needs", []) if n["institution_id"] in ids]
    st.subheader("Needs to review")
    if not needs:
        st.write("The service returned no needs for the institutions shown.")
    for need in needs:
        st.markdown(
            f"- {FLAGS.get(need['flag'], need['flag'])} · "
            f"**{need['institution_id']}**: {need['message']}"
        )


def _show_result(result):
    status = result.get("status")
    if status == "UNAVAILABLE":
        st.info(result.get("message", "No result is available for these records."))
        return
    if status == "VALID":
        st.success(f"Records are valid. Snapshot created: {result['snapshot_id']}")
    elif status == "INVALID":
        st.error(f"{len(result['errors'])} problem(s) found. No snapshot was created.")
        st.dataframe(pd.DataFrame(result["errors"]), hide_index=True)
        st.download_button(
            "Download errors", safe_csv(result["errors"]),
            file_name="registry_errors.csv", mime="text/csv",
        )
    else:
        st.error(f"Unrecognised validation status: {status}")
        return
    provenance(result, data_status=result.get("data_status"))
    for warning in result.get("warnings", []):
        st.warning(warning)
    if status == "VALID":
        _capacity(result)


def render(services, context):
    st.header("Institution registry")
    st.caption(f"Active snapshot: {context.get('snapshot_id') or 'none'}")
    _state()
    try:
        columns = services.registry_template()
    except Exception as error:
        st.error(f"Could not load the registry templates: {error}")
        return

    for tab, (name, label) in zip(st.tabs(list(TABLES.values())), TABLES.items()):
        with tab:
            _table_input(name, columns[name])

    records = st.session_state[CURRENT]
    if context.get("validated_records") is not None and records != context["validated_records"]:
        context["registry_draft_changed"] = True
        context["plan_stale"] = True
    saved = st.session_state.get(RESULT)
    if saved is not None and saved["records"] != records:
        context["run_id"] = None
        context["registry_draft_changed"] = True
    empty = not records["institutions"]
    if empty:
        st.info("Upload a CSV or add rows to the Institutions table to begin.")
    if st.button("Validate and create snapshot", type="primary", disabled=empty):
        st.session_state.pop(RESULT, None)
        try:
            with st.spinner("Validating..."):
                result = services.validate_registry(deepcopy(records))
        except Exception as error:
            st.error(f"Validation failed: {error}")
            return
        st.session_state[RESULT] = {"result": result, "records": deepcopy(records)}
        if result.get("status") == "VALID":
            context["snapshot_id"] = result["snapshot_id"]
            context["run_id"] = None  # an earlier solution no longer applies
            context["registry_draft_changed"] = False
            st.rerun()

    saved = st.session_state.get(RESULT)
    if saved is None:
        return
    if saved["records"] != records:
        st.warning("Records changed after the last validation. Validate again to see results.")
        return
    _show_result(saved["result"])
