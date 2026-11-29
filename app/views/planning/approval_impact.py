import streamlit as st

from ._display import crore


def render(services, context):
    data = services.planning_fixture()
    scenario = context["planning_preview_scenario"]
    current = data[scenario]
    result = current["result"]
    st.subheader("Draft review")
    st.caption("MOCK · Unverified reference allocation")
    reviewer = st.text_input("Reviewer")
    reason = st.text_area("Review reason")
    selected = set(result["selected"])
    names = [p["name"] for p in current["projects"] if p["id"] in selected]
    brief = "\n".join([
        "# Planning brief · MOCK",
        f"Reference scenario: {scenario}",
        f"Allocated: {crore(result['spent'])}",
        f"Protected salary: {crore(result['salary'])}",
        f"Unallocated: {crore(result['unallocated'])}",
        f"Selected projects: {', '.join(names) or 'None'}",
        f"Source: {data['source']}",
        f"Reviewer: {reviewer.strip() or 'Pending'}",
        f"Review reason: {reason.strip() or 'Pending'}",
        "Approval status: Unverified mock draft",
    ])
    st.text(brief)
    pending = context.get("planning_preview_pending", False)
    st.download_button("Download mock draft", brief, file_name="planning-draft.md",
                       mime="text/markdown", disabled=pending)
    st.button("Approve plan", disabled=True)
    if pending:
        st.warning("Load the pending scenario result before downloading its draft.")
    st.caption("Approval requires a current result verified by the connected service.")
    st.subheader("Decision history")
    st.info("No recorded decisions for this simulated plan.")

    st.subheader("SDG 12 plan and actuals")
    reuse = data["reuse"]
    supplied = reuse["transferred"] + reuse["purchased"]
    planned = [
        ("Readers supplied", f"{supplied} of {reuse['required']}"),
        ("Readers reused", str(reuse["transferred"])),
        ("Material cost", f"BDT {reuse['reuse_bdt']:,}"),
    ] if "A11" in selected else []
    if planned:
        st.table([{"Measure": measure, "Planned": value, "Observed": "Unavailable"}
                  for measure, value in planned])
    else:
        st.info("This reference portfolio has no selected resource reuse project.")
    st.caption("Observed spending and outcomes are unavailable for simulated plans.")
