import streamlit as st


def render(services, context):
    data = services.planning_fixture()
    bundle = data[context["planning_preview_scenario"]]["reuse"]
    reuse = dict(data["reuse"])
    reuse.update(required=bundle["demand"], surplus=data[context["planning_preview_scenario"]]["stock"],
                 transferred=bundle["transferred"], purchased=bundle["purchased"],
                 reuse_bdt=bundle["material_cost_bdt"], new_bdt=bundle["all_new_material_cost_bdt"])
    st.subheader("Reusable sustainability readers")
    supplied = reuse["transferred"] + reuse["purchased"]
    demand, stock, unmet = st.columns(3)
    demand.metric("Readers required", reuse["required"])
    stock.metric("Compatible surplus", reuse["surplus"])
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
    st.caption("This reference case contains no repairable readers; stock is compatible and transfer costs are included.")

    st.subheader("Cost comparison")
    reuse_cost, new_cost, savings = st.columns(3)
    reuse_cost.metric("Transfer + purchase", f"BDT {reuse['reuse_bdt']:,}")
    new_cost.metric("Buy all new", f"BDT {reuse['new_bdt']:,}")
    if supplied == reuse["required"]:
        savings.metric("Modelled material cost avoided", f"BDT {reuse['new_bdt'] - reuse['reuse_bdt']:,}")
        st.caption(
            f"Both options supply {reuse['required']} readers. "
            "The difference is already reflected in the reference cost of project A11."
        )
        st.bar_chart(
            {"Option": ["Transfer + purchase", "Buy all new"],
             "Cost (BDT)": [reuse["reuse_bdt"], reuse["new_bdt"]]},
            x="Option", y="Cost (BDT)",
        )
    else:
        st.warning("The two options supply different quantities. Equal-service savings are unavailable.")
