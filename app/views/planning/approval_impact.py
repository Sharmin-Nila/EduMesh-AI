import streamlit as st

from ._display import crore


def render(services, context):
    data = services.planning_fixture()
    scenario = context["planning_preview_scenario"]
    current = data[scenario]
    result = current["result"]
    st.subheader("Draft review")
    st.caption("Verified solver result · selected institution snapshot · human review only")
    reviewer = st.text_input("Reviewer label (demo only; avoid personal names)")
    reason = st.text_area("Review reason")
    selected = set(result["selected"] or ())
    names = [p["name"] for p in current["projects"] if p["id"] in selected]
    brief = "\n".join([
        "# EduMesh planning brief · simulated",
        f"Scenario: {scenario}",
        f"Solver status: {result['status']}",
        f"Input hash: {result['input_hash']}",
        f"Registry snapshot: {current.get('registry_snapshot_id', 'reference example')}",
        f"Chosen option: {services.active_run().get('option_label', 'Recommended plan')}",
        f"Allocated: {crore(result['spent'])}",
        f"Protected salary: {crore(result['salary'])}",
        f"Unallocated: {crore(result['unallocated'])}",
        f"Selected projects: {', '.join(names) or 'None'}",
        f"Source: {data['source']}",
        f"Reviewer: {reviewer.strip() or 'Pending'}",
        f"Review reason: {reason.strip() or 'Pending'}",
        "Approval status: Human review only; no spending authorization",
    ])
    st.text(brief)
    pending = context.get("planning_preview_pending", False)
    st.download_button("Download planning draft", brief, file_name="planning-draft.md",
                       mime="text/markdown", disabled=pending or not result.get("verified"))
    if st.button("Record human review", disabled=pending or not result.get("verified")):
        try:
            receipt = services.record_review(scenario, reviewer, reason)
        except ValueError as error:
            st.error(str(error))
        else:
            st.success(f"Review recorded for input {receipt['input_hash'][:12]}.")
    if pending:
        st.warning("Load the pending scenario result before downloading its draft.")
    st.caption("A recorded review documents scrutiny of this exact result; it does not authorize expenditure.")
    st.subheader("Decision history")
    history = services.review_history()
    if history:
        st.dataframe([{"Time (UTC)": row["timestamp_utc"], "Reviewer": row["reviewer"],
                       "Reason": row["reason"], "Input": row["input_hash"][:12],
                       "Points": row["points"]} for row in history], hide_index=True)
    else:
        st.info("No reviews recorded yet.")

    st.subheader("SDG 12 plan and actuals")
    reuse = current["reuse"]
    supplied = reuse["transferred"] + reuse["purchased"]
    planned = [
        ("Readers supplied", f"{supplied} of {reuse['demand']}"),
        ("Readers reused", str(reuse["transferred"])),
        ("Material cost", f"BDT {reuse['material_cost_bdt']:,}"),
    ] if "A11" in selected else []
    if planned:
        st.table([{"Measure": measure, "Planned": value, "Observed": "Unavailable"}
                  for measure, value in planned])
    else:
        st.info("This reference portfolio has no selected resource reuse project.")
    st.caption("Observed spending and outcomes are unavailable for simulated plans.")
