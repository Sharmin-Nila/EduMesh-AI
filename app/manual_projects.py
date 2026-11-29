"""Plain-language entry of officer-proposed investments for the exact scope."""

from decimal import Decimal

import streamlit as st


CRORE = 10_000_000
CATEGORIES = ("Safety", "More places", "Teaching", "Practical skills", "Research", "Other")
URGENCY = {"Some need": 30, "Clear need": 60, "Urgent need": 100}
EQUITY = {"Broad benefit": 2, "Helps an underserved group": 4, "Strong equity priority": 6}
RESOURCE = {"Mostly new resources": 1, "Some existing resources": 3, "Uses existing resources well": 5}
READINESS = {"Not ready yet": 1, "Partly ready": 3, "Ready to start": 5}
EVIDENCE = {"Idea only": 1, "Records need review": 2, "Checked local records": 4}


def render(draft, snapshot, context):
    proposals = draft.setdefault("custom_projects", [])
    selected = set(draft["selected_ids"])
    institutions = {row["institution_id"]: row["name"]
                    for row in snapshot["records"]["institutions"]
                    if row["institution_id"] in selected}
    if not institutions:
        return
    st.subheader("Your own investment ideas")
    st.write("Add a local action that is missing from the example catalogue. EduMesh scores the five visible policy factors, then optimizes its cost alongside the other options.")
    if proposals:
        st.dataframe([
            {"Project": row["name"], "Institution": institutions.get(row["institution_id"], "Outside selection"),
             "Cost · cr": row["cost"] / CRORE,
             "Evidence": next(label for label, points in EVIDENCE.items() if points == row["evidence"])}
            for row in proposals
        ], hide_index=True, width="stretch")
        labels = {f"{row['name']} ({row['id']})": row["id"] for row in proposals}
        left, right = st.columns([3, 1])
        remove = left.selectbox("Remove an idea", list(labels), label_visibility="collapsed")
        if right.button("Remove idea", use_container_width=True):
            proposals[:] = [row for row in proposals if row["id"] != labels[remove]]
            draft["costs_reviewed"] = False
            context["plan_stale"] = True
            st.rerun()
    with st.form("officer_project_form", clear_on_submit=True):
        a, b = st.columns(2)
        name = a.text_input("What action would you fund?", placeholder="Example: Repair the library roof")
        institution_id = b.selectbox("Which institution benefits?", list(institutions),
                                    format_func=institutions.get)
        a, b = st.columns(2)
        category = a.selectbox("Purpose", CATEGORIES)
        cost = b.number_input("Estimated one-time cost · crore BDT", min_value=0.01,
                              value=1.0, step=0.25, format="%.2f")
        st.caption("These questions determine the transparent 30-point priority score. They are judgments to review, not predicted outcomes.")
        a, b = st.columns(2)
        urgency = a.selectbox("How strong is the need?", list(URGENCY))
        equity = b.selectbox("Who benefits?", list(EQUITY))
        a, b = st.columns(2)
        resource = a.selectbox("Use of existing resources", list(RESOURCE))
        readiness = b.selectbox("Can the action start?", list(READINESS))
        evidence = st.selectbox("How well is the need documented?", list(EVIDENCE))
        source = st.text_input("Evidence note or record ID", placeholder="Example: School inspection 2026")
        submitted = st.form_submit_button("Add this investment idea", type="primary")
    if not submitted:
        return
    if not name.strip() or not source.strip():
        st.error("Enter the action name and an evidence note or record ID.")
        return
    used = {row["id"] for row in proposals}
    number = 1
    while f"USER-A{number:02d}" in used:
        number += 1
    proposals.append({
        "id": f"USER-A{number:02d}", "name": name.strip(),
        "institution_id": institution_id, "category": category.lower().replace(" ", "_"),
        "cost": int(Decimal(str(cost)) * CRORE),
        "need_percent": URGENCY[urgency], "equity": EQUITY[equity],
        "resource": RESOURCE[resource], "readiness": READINESS[readiness],
        "evidence": EVIDENCE[evidence], "source_id": source.strip(),
    })
    draft["costs_reviewed"] = False
    context["plan_stale"] = True
    st.rerun()
