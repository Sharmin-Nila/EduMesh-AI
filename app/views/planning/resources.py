import streamlit as st


def render(services, context):
    data = services.planning_fixture()
    current = data[context["planning_preview_scenario"]]
    bundle = current["reuse"]
    reuse = dict(data["reuse"])
    reuse.update(required=bundle["demand"], surplus=current["stock"],
                 transferred=bundle["transferred"], purchased=bundle["purchased"],
                 reuse_bdt=bundle["material_cost_bdt"], new_bdt=bundle["all_new_material_cost_bdt"])
    if run := context.get("custom_scenario"):
        if snapshot_id := run.get("registry_snapshot_id"):
            snapshot = context.get("validated_snapshots", {}).get(snapshot_id)
            if snapshot:
                institutions = {row["institution_id"]: row["name"] for row in snapshot["records"]["institutions"]}
                readers = [row for row in snapshot["records"].get("assets", [])
                           if row["asset_type"] == "reader" and row["safe"]
                           and row["compatible"] and row["transferable_quantity"] > 0
                           and row["institution_id"] in run["selected_institution_ids"]]
                reuse["source"] = (
                    ", ".join(sorted({institutions[row["institution_id"]] for row in readers}))
                    if bundle["transferred"] else "No transfer in this scenario"
                )
                reuse["recipient"] = "Selected secondary institutions"
                reuse["condition"] = "Recorded safe stock" if readers else "No transferable inventory"
                reuse["compatibility"] = "Compatible" if readers else "UNKNOWN"
    st.subheader("Reusable sustainability readers")
    supplied = reuse["transferred"] + reuse["purchased"]
    demand, stock, unmet = st.columns(3)
    demand.metric("Readers required", reuse["required"])
    stock.metric("Compatible surplus", reuse["surplus"] if reuse["surplus"] is not None else "UNKNOWN")
    unmet.metric("Unmet demand", max(0, reuse["required"] - supplied))

    st.subheader("Stock and delivery")
    st.table([
        {
            "Option": "Transfer",
            "Source": reuse["source"],
            "Recipient": reuse["recipient"],
            "Readers": reuse["transferred"],
            "Condition and compatibility": f"{reuse['condition']} · {reuse['compatibility']}",
        },
        {
            "Option": "Buy new",
            "Source": "Supplier",
            "Recipient": reuse["recipient"],
            "Readers": reuse["purchased"],
            "Condition and compatibility": "New · Matching edition",
        },
    ])
    st.caption("Transferable quantity comes from the selected registry assets. Repairable readers have no quantity or cost record in this example.")

    st.subheader("Cost comparison")
    reuse_cost, new_cost, savings = st.columns(3)
    reuse_cost.metric("Transfer + purchase", f"BDT {reuse['reuse_bdt']:,}")
    new_cost.metric("Buy all new", f"BDT {reuse['new_bdt']:,}")
    if supplied == reuse["required"]:
        savings.metric("Modelled material cost avoided", f"BDT {reuse['new_bdt'] - reuse['reuse_bdt']:,}")
        st.caption(
            f"Both options supply {reuse['required']} readers. "
            "The difference is already included once in the cost of project A11."
        )
        st.bar_chart(
            {"Option": ["Transfer + purchase", "Buy all new"],
             "Cost (BDT)": [reuse["reuse_bdt"], reuse["new_bdt"]]},
            x="Option", y="Cost (BDT)",
        )
    else:
        st.warning("The two options supply different quantities. Equal-service savings are unavailable.")
