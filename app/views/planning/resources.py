import streamlit as st


def render(services, context):
    reuse = services.planning_fixture()["reuse"]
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
    st.caption("Repair and sharing have no cost or quantity data in this mock fixture.")

    st.subheader("Cost comparison")
    reuse_cost, new_cost, savings = st.columns(3)
    reuse_cost.metric("Transfer + purchase", f"BDT {reuse['reuse_bdt']:,}")
    new_cost.metric("Buy all new", f"BDT {reuse['new_bdt']:,}")
    if supplied == reuse["required"]:
        savings.metric("Net material savings", f"BDT {reuse['new_bdt'] - reuse['reuse_bdt']:,}")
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
