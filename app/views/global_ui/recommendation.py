"""D1–D4 · Budget Recommendation: Summary, Funded Projects, Deferred Needs & SDG 12 Resource Use."""

from __future__ import annotations

from collections import Counter

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import ui
from app.components.header import navigate, subnav
from app.demo.portfolio_registry import demo_registry
from app.plan_presentation import budget_distribution, category_distribution, level_distribution, selected_projects
from app.views.intelligence import registry as registry_view
from edumesh.demo import CAPS_CRORE, FLOORS_CRORE
from edumesh.optimizer import LEVELS

SUBTABS = [
    ("rec_summary", "Summary"),
    ("rec_funded", "Projects Funded"),
    ("rec_deferred", "Deferred & Unfunded"),
    ("rec_sdg12", "Sustainability & Reuse (SDG 12)"),
]


def plan_ready(context: dict) -> bool:
    run = context.get("custom_scenario")
    return bool(
        run
        and run.get("registry_snapshot_id") == context.get("snapshot_id")
        and not context.get("registry_draft_changed")
        and not context.get("plan_stale")
    )


def render_missing_plan_state(services, context, page_label: str):
    if context.get("custom_scenario") and (context.get("plan_stale") or context.get("registry_draft_changed")):
        ui.empty_state(
            "🔄",
            "Your planning inputs changed",
            f"Previous results are out of date and cannot be shown as current in {page_label}. Recalculate your plan to generate a fresh, verified recommendation.",
        )
        c1, c2 = st.columns(2)
        if c1.button("Return to Local Planning to recalculate →", type="primary", use_container_width=True, key=f"stale_go_{page_label}"):
            st.session_state["wizard_step"] = 4
            navigate(context, "local_planning")
            st.rerun()
        if c2.button("Load guided reference example", use_container_width=True, key=f"stale_demo_{page_label}"):
            _quick_demo(services, context)
    else:
        ui.empty_state(
            "🧭",
            "No budget recommendation yet",
            "Create a plan in Local Planning or launch the 6-institution guided example in one click to inspect a full verified allocation.",
        )
        c1, c2 = st.columns(2)
        if c1.button("Start planning →", type="primary", use_container_width=True, key=f"empty_plan_{page_label}"):
            st.session_state["wizard_step"] = 0
            navigate(context, "local_planning")
            st.rerun()
        if c2.button("Try guided example", use_container_width=True, key=f"empty_demo_{page_label}"):
            _quick_demo(services, context)


def _quick_demo(services, context):
    snapshot = services.reset_demo_registry()
    registry_view.load_draft(demo_registry())
    context["registry_draft_changed"] = False
    context["registry_editor_refresh_required"] = False
    context["currency"] = "BDT"
    context["display_units"] = "crore"
    context["plan_name"] = "Guided reference example"
    context["country"] = "BGD"
    services.solve_registry_plan(
        selected_ids=[row["institution_id"] for row in snapshot["records"]["institutions"]],
        total_crore=100,
        protected_crore=10,
        commitments_crore=0,
        reserve_crore=5,
        supplemental_inputs={},
        floors=FLOORS_CRORE,
        caps=CAPS_CRORE,
    )
    st.rerun()


def _unallocated_reasons(run: dict, cur: str, context: dict) -> list[str]:
    result = run["result"]
    unalloc = result["unallocated"]
    if unalloc <= 0:
        return ["All flexible funds were allocated to eligible projects."]
    selected = set(result["selected"] or ())
    deferred_eligible = [p for p in run["problem"]["projects"] if p["eligible"] and p["id"] not in selected]
    deferred_unverified = [p for p in run["problem"]["projects"] if p["eligibility_status"] == "NEEDS_VERIFICATION"]
    reasons = []
    if not deferred_eligible:
        reasons.append("Catalogue exhausted: every eligible candidate project in this scope is already funded.")
    else:
        cheapest = min(p["cost"] for p in deferred_eligible)
        if cheapest > unalloc:
            reasons.append(
                f"Indivisible project costs: the lowest-cost remaining eligible option costs {ui.money(cheapest, currency=cur, context=context)}, "
                f"which exceeds the {ui.money(unalloc, currency=cur, context=context)} unallocated balance."
            )
        conflicts = run["problem"].get("conflicts") or []
        conflict_ids = {pid for pair in conflicts for pid in pair}
        if any(p["id"] in conflict_ids for p in deferred_eligible):
            reasons.append("Mutual-exclusion rule: a deferred option conflicts with an already selected option (e.g. lab repair vs replacement).")
        caps = run["problem"].get("caps") or {}
        for lvl, cap_val in caps.items():
            if result["by_level"].get(lvl, 0) >= cap_val:
                reasons.append(f"Level funding cap reached for {ui.LEVEL_LABEL.get(lvl, lvl.title())}.")
    if deferred_unverified:
        reasons.append(f"{len(deferred_unverified)} candidate(s) need local verification before funds can be assigned.")
    if not reasons:
        reasons.append("Remaining balance reflects hard constraints (prerequisites, level caps, or cost tie-breaking).")
    return reasons


def _render_option_picker(base_run: dict, cur: str, context: dict):
    alternatives = base_run.get("alternatives") or []
    if not alternatives:
        return
    recommended = base_run["result"]
    project_names = {r["id"]: r["name"] for r in base_run["problem"]["projects"]}

    with st.expander(f"Compare & switch plan options (Recommended + {len(alternatives)} re-solved alternatives)", expanded=True):
        st.caption(
            "Each alternative re-solves the exact same budget and institution scope after requiring or excluding one eligible project. "
            "Choosing an option updates Recommendation, Explain & Compare, and Review & Export."
        )
        cols = st.columns(len(alternatives) + 1)
        current_choice = context.get("chosen_plan", 0)

        with cols[0]:
            with ui.card("opt-rec", soft=current_choice == 0):
                ui.html(ui.badge("Highest policy score", "ok" if current_choice == 0 else "neutral"))
                st.markdown("**Recommended plan**")
                st.markdown(f"**{recommended['points']} pts** · {len(recommended['selected'])} projects")
                st.caption(f"Spent: {ui.money(recommended['spent'], currency=cur, context=context)}")
                if st.button(
                    "Active ✓" if current_choice == 0 else "Inspect plan",
                    type="primary" if current_choice == 0 else "secondary",
                    use_container_width=True,
                    disabled=current_choice == 0,
                    key="rec_opt_0",
                ):
                    context["chosen_plan"] = 0
                    st.rerun()

        for idx, opt in enumerate(alternatives, 1):
            delta_pts = opt["result"]["points"] - recommended["points"]
            changes = []
            if opt["added"]:
                changes.append("+ " + ", ".join(project_names[p] for p in opt["added"]))
            if opt["removed"]:
                changes.append("− " + ", ".join(project_names[p] for p in opt["removed"]))
            with cols[idx]:
                with ui.card(f"opt-alt-{idx}", soft=current_choice == idx):
                    ui.html(ui.badge(f"{delta_pts:+d} pts vs main", "info" if current_choice == idx else "neutral"))
                    st.markdown(f"**Alt {idx}: {opt['label']}**")
                    st.markdown(f"**{opt['result']['points']} pts** · {len(opt['result']['selected'])} projects")
                    st.caption(f"Spent: {ui.money(opt['result']['spent'], currency=cur, context=context)} · {'; '.join(changes)}")
                    if st.button(
                        "Active ✓" if current_choice == idx else f"Use Alternative {idx}",
                        type="primary" if current_choice == idx else "secondary",
                        use_container_width=True,
                        disabled=current_choice == idx,
                        key=f"rec_opt_{idx}",
                    ):
                        context["chosen_plan"] = idx
                        st.rerun()


def _render_summary(services, base_run, run, cur, u_lbl, context):
    _render_option_picker(base_run, cur, context)
    run = services.active_run()
    result = run["result"]
    budget = run["problem"]["budget"]
    protected_sum = budget["salary"] + budget["protected"] + budget["commitments"] + budget["reserve"]

    # Top KPIs — full accounting
    ui.kpis([
        {"label": "Total budget", "value": ui.money(budget["total"], currency=cur, context=context), "note": f"FY {run['problem'].get('fiscal_year', '—')} · {len(run.get('selected_institution_ids', []))} institutions", "tone": "#12324A"},
        {"label": "Protected & reserve", "value": ui.money(protected_sum, currency=cur, context=context), "note": f"Includes {ui.money(budget['salary'], currency=cur, context=context)} locked payroll", "tone": "#64748B"},
        {"label": "Allocated to projects", "value": ui.money(result["spent"], currency=cur, context=context), "note": f"{len(result['selected'])} funded of {len(run['problem']['projects'])} candidates", "tone": "#0F766E"},
        {"label": "Unallocated balance", "value": ui.money(result["unallocated"], currency=cur, context=context), "note": f"{100 * result['unallocated'] / result['flexible']:.1f}% of flexible funds" if result["flexible"] else "No flexible funds", "tone": "#D97706"},
        {"label": "Policy score (rubric)", "value": f"{result['points']}", "unit": "pts", "note": f"Solver: {result['status']} · Verified ✓", "tone": "#2563EB"},
    ])

    if run.get("missing_evidence"):
        ui.callout(
            f"{len(run['missing_evidence'])} evidence item(s) need local verification ({'; '.join(run['missing_evidence'][:3])}). Affected projects are held out until verified.",
            kind="warn",
            title="Evidence items requiring verification",
        )

    # Side-by-side: Budget Waterfall + Funding by Purpose
    ui.section("Budget accounting & investment mix", "Every unit of your budget is accounted for across locked obligations, funded projects, and unallocated balance.")
    lines = budget_distribution(run)
    factor = ui.UNITS[ui.unit_key(context)][0]
    left, right = st.columns([1.25, 1.0], gap="medium")

    with left:
        vals = [
            budget["total"] / factor,
            -budget["salary"] / factor,
            -budget["protected"] / factor,
            -budget["commitments"] / factor,
            -budget["reserve"] / factor,
            -result["spent"] / factor,
            0,
        ]
        labels = ["Total", "Salary", "Protected", "Commitments", "Reserve", "Projects", "Unallocated"]
        disp = [budget["total"], budget["salary"], budget["protected"], budget["commitments"], budget["reserve"], result["spent"], result["unallocated"]]
        fig_w = go.Figure(
            go.Waterfall(
                x=labels,
                measure=["absolute", "relative", "relative", "relative", "relative", "relative", "total"],
                y=vals,
                text=[f"{v / factor:,.2f}" for v in disp],
                textposition="outside",
                connector=dict(line=dict(color="#CBD5E1")),
                increasing=dict(marker=dict(color="#12324A")),
                decreasing=dict(marker=dict(color="#0F766E")),
                totals=dict(marker=dict(color="#64748B")),
            )
        )
        fig_w.update_layout(yaxis_title=f"{cur} ({u_lbl})", showlegend=False, margin=dict(l=8, r=14, t=26, b=8))
        acct_df = pd.DataFrame([
            {
                "Budget line": row["Item"],
                f"Amount ({cur} {u_lbl})": round(row["BDT"] / factor, 2),
                "Share of total (%)": row["Share of total (%)"],
                "Category": row["Type"],
            }
            for row in lines
        ])
        ui.chart_card(
            fig_w,
            key="rec-waterfall",
            title="How is every unit of the budget accounted for?",
            subtitle="Complete 6-line accounting from total budget through locked obligations to selected projects and unallocated balance.",
            source=f"Verified CP-SAT run · {result['input_hash'][:12]}",
            period=f"FY {run['problem'].get('fiscal_year', '—')}",
            meaning="All six lines reconcile exactly in integer currency units. Salaries and protected obligations are never touched by project selection.",
            height=340,
            table=acct_df,
        )

    with right:
        cats = category_distribution(run)
        cat_rows = [
            {
                "Purpose": c["Project purpose"],
                "Projects": c["Projects"],
                f"Amount ({cur} {u_lbl})": round((c["Crore BDT"] * 10_000_000) / factor, 2),
            }
            for c in cats
        ]
        fig_p = go.Figure()
        if cat_rows:
            cdf = pd.DataFrame(cat_rows).sort_values(f"Amount ({cur} {u_lbl})")
            fig_p.add_trace(
                go.Bar(
                    x=cdf[f"Amount ({cur} {u_lbl})"],
                    y=cdf["Purpose"],
                    orientation="h",
                    marker_color=ui.PRIMARY,
                    text=[f"{v:,.2f} {u_lbl} ({n})" for v, n in zip(cdf[f"Amount ({cur} {u_lbl})"], cdf["Projects"])],
                    textposition="outside",
                    cliponaxis=False,
                )
            )
            fig_p.update_layout(xaxis_title=f"{cur} ({u_lbl})", yaxis_title=None, margin=dict(l=8, r=64, t=16, b=8))
        ui.chart_card(
            fig_p,
            key="rec-purpose",
            title="Where does flexible project funding go by purpose?",
            subtitle="Separates safety, repair, practical delivery, construction, research, and SDG 12 circular packs.",
            source="Selected portfolio projects",
            meaning="Visible purpose breakdown lets reviewers verify whether capital prioritizes urgent repairs & practical delivery over costly replacement.",
            height=340,
            table=pd.DataFrame(cat_rows) if cat_rows else None,
        )

    # Funding by education level in exact Primary -> Secondary -> College -> TVET -> Higher order
    lvl_rows = []
    chosen_ids = set(result["selected"])
    counts = Counter(p["level"] for p in run["problem"]["projects"] if p["id"] in chosen_ids)
    for lvl in LEVELS:
        amt = result["by_level"].get(lvl, 0)
        share = round(100 * amt / result["spent"], 1) if result["spent"] else 0.0
        lvl_rows.append({
            "Education level": ui.LEVEL_LABEL[lvl],
            "Projects": counts[lvl],
            f"Amount ({cur} {u_lbl})": round(amt / factor, 2),
            "Share of project funds (%)": share,
        })
    lvl_df = pd.DataFrame(lvl_rows)
    fig_lvl = go.Figure(
        go.Bar(
            x=lvl_df[f"Amount ({cur} {u_lbl})"],
            y=lvl_df["Education level"],
            orientation="h",
            marker_color=["#0F766E", "#14B8A6", "#2563EB", "#7C3AED", "#D97706"],
            text=[f"{v:,.2f} {u_lbl} ({s:.1f}% · {n} proj)" for v, s, n in zip(lvl_df[f"Amount ({cur} {u_lbl})"], lvl_df["Share of project funds (%)"], lvl_df["Projects"])],
            textposition="outside",
            cliponaxis=False,
        )
    )
    fig_lvl.update_layout(
        yaxis=dict(categoryorder="array", categoryarray=list(reversed([ui.LEVEL_LABEL[l] for l in LEVELS])), title=None),
        xaxis_title=f"Allocated project funding · {cur} ({u_lbl})",
        margin=dict(l=8, r=110, t=16, b=8),
    )
    ui.chart_card(
        fig_lvl,
        key="rec-levels",
        title="How is project funding distributed across education levels?",
        subtitle="Ordered strictly Primary → Secondary → College → TVET → Higher education, with share of allocated project funds.",
        source=f"Verified portfolio · {ui.money(result['spent'], currency=cur, context=context)} allocated",
        meaning="Every level's minimum floor and higher-education cap are respected as hard constraints.",
        height=300,
        table=lvl_df,
    )

    # Unallocated explanation + Top priorities / Unmet needs
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        with ui.card("rec-unalloc", soft=True):
            ui.card_title(
                f"Why does {ui.money(result['unallocated'], currency=cur, context=context)} remain unallocated?",
                "Unallocated funds are neither automatic savings nor an accounting error.",
            )
            for reason in _unallocated_reasons(run, cur, context):
                st.markdown(f"- {reason}")
            st.caption("EduMesh never invents filler projects just to spend 100% of flexible funds.")
    with c2:
        with ui.card("rec-highlights"):
            ui.card_title("Next steps & wider context", "Inspect individual choices or move to human review.")
            deferred_n = len(run["problem"]["projects"]) - len(result["selected"])
            st.markdown(
                f"- **{len(result['selected'])} projects funded** totaling {ui.money(result['spent'], currency=cur, context=context)}.\n"
                f"- **{deferred_n} candidate options** were deferred, ineligible, or need verification.\n"
                "- Want historical cross-country context? Use Global Insights (kept separate from local solver calculations)."
            )
            b1, b2, b3 = st.columns(3)
            if b1.button("Explain choices →", type="primary", use_container_width=True, key="rec_go_exp"):
                navigate(context, "explain_compare", subtab="ec_why")
                st.rerun()
            if b2.button("Review & Export →", use_container_width=True, key="rec_go_rep"):
                navigate(context, "reports_methods", subtab="rm_export")
                st.rerun()
            if b3.button("Global Context", use_container_width=True, key="rec_go_gi"):
                navigate(context, "global_insights", subtab="gi_compare")
                st.rerun()


def _render_funded(run, cur, u_lbl, context):
    selected_ids = set(run["result"]["selected"])
    mandatory = set(run["problem"].get("required") or ())
    funded = [p for p in run["problem"]["projects"] if p["id"] in selected_ids]
    factor = ui.UNITS[ui.unit_key(context)][0]

    ui.kpis([
        {"label": "Funded projects", "value": str(len(funded)), "tone": "#0F766E"},
        {"label": "Total project allocation", "value": ui.money(run["result"]["spent"], currency=cur, context=context), "note": "Matches Summary allocation exactly", "tone": "#12324A"},
        {"label": "Mandatory safety actions", "value": str(sum(1 for p in funded if p["id"] in mandatory)), "tone": "#B42318"},
        {"label": "Average policy score", "value": f"{sum(p['points'] for p in funded) / len(funded):.1f}" if funded else "—", "unit": "/ 30 pts", "tone": "#2563EB"},
    ])

    if not funded:
        ui.empty_state("📭", "No projects selected", "All flexible funds remain unallocated under the current constraints.")
        return

    # Filters
    f1, f2, f3, f4 = st.columns([1.2, 1.3, 1.5, 1.2])
    lvls = ["All levels", *[ui.LEVEL_LABEL[l] for l in LEVELS]]
    pick_lvl = f1.selectbox("Education level", lvls, key="d2_lvl")
    purposes = ["All purposes", *sorted({p["category"].replace("_", " ").title() for p in funded})]
    pick_purp = f2.selectbox("Purpose", purposes, key="d2_purp")
    q = f3.text_input("Search project", placeholder="Search name or evidence...", key="d2_q").strip().lower()
    sort_by = f4.selectbox("Sort by", ("Policy points (high → low)", "Cost (high → low)", "Cost (low → high)"), key="d2_sort")

    shown = [
        p for p in funded
        if (pick_lvl == "All levels" or ui.LEVEL_LABEL[p["level"]] == pick_lvl)
        and (pick_purp == "All purposes" or p["category"].replace("_", " ").title() == pick_purp)
        and (not q or q in f"{p['id']} {p['name']} {p['reason']}".lower())
    ]
    if sort_by.startswith("Policy"):
        shown.sort(key=lambda p: (-p["points"], p["cost"]))
    elif "high → low" in sort_by:
        shown.sort(key=lambda p: -p["cost"])
    else:
        shown.sort(key=lambda p: p["cost"])

    # 2-column project cards
    for i in range(0, len(shown), 2):
        cols = st.columns(2, gap="medium")
        for col, proj in zip(cols, shown[i : i + 2]):
            with col:
                with ui.card(f"d2-proj-{proj['id']}"):
                    is_mand = proj["id"] in mandatory
                    badges = [
                        ui.badge(ui.LEVEL_LABEL[proj["level"]], "historical"),
                        ui.badge(proj["category"].replace("_", " ").title(), "neutral"),
                    ]
                    if is_mand:
                        badges.append(ui.badge("Mandatory safety", "err"))
                    ui.html(
                        f'<div class="em-project-head">'
                        f'<div class="em-project-name">{proj["id"]} · {proj["name"]}</div>'
                        f'<div class="em-project-cost">{ui.money(proj["cost"], currency=cur, context=context)}</div></div>'
                        f'<div class="em-badges" style="margin-bottom:.45rem">{"".join(badges)}</div>'
                        f'<div class="em-small"><b>Policy score:</b> {proj["points"]} / 30 pts '
                        f'(Need {proj["components"][0]} · Equity {proj["components"][1]} · Resource {proj["components"][2]} · '
                        f'Readiness {proj["components"][3]} · Evidence {proj["components"][4]})</div>'
                        f'<div class="em-meter"><span style="width:{100 * proj["points"] / 30:.1f}%"></span></div>'
                        f'<div class="em-small" style="margin:.4rem 0 .65rem"><b>Evidence:</b> {proj["reason"].capitalize()}.</div>'
                    )
                    if st.button("Why selected? Inspect breakdown →", use_container_width=True, key=f"d2_why_{proj['id']}"):
                        navigate(context, "explain_compare", subtab="ec_why", em_explain_project_id=proj["id"])
                        st.rerun()

    # Full table + CSV export
    full_df = pd.DataFrame([
        {
            "ID": p["id"],
            "Project": p["name"],
            "Level": ui.LEVEL_LABEL[p["level"]],
            "Purpose": p["category"].replace("_", " ").title(),
            f"Cost ({cur} {u_lbl})": round(p["cost"] / factor, 2),
            "Policy points": p["points"],
            "Need": p["components"][0],
            "Equity": p["components"][1],
            "Resource": p["components"][2],
            "Readiness": p["components"][3],
            "Evidence": p["components"][4],
            "Reason": p["reason"],
        }
        for p in funded
    ])
    with st.expander("View complete funded projects table & download CSV"):
        st.dataframe(full_df, hide_index=True, width="stretch")
        st.download_button(
            "Download funded projects CSV",
            full_df.to_csv(index=False),
            file_name="edumesh-funded-projects.csv",
            mime="text/csv",
            key="d2_csv",
        )


def _render_deferred(run, cur, u_lbl, context):
    selected_ids = set(run["result"]["selected"])
    unfunded = [p for p in run["problem"]["projects"] if p["id"] not in selected_ids]
    elig_def = [p for p in unfunded if p["eligible"]]
    needs_ver = [p for p in unfunded if p["eligibility_status"] == "NEEDS_VERIFICATION"]
    inelig = [p for p in unfunded if not p["eligible"] and p["eligibility_status"] != "NEEDS_VERIFICATION"]

    ui.kpis([
        {"label": "Eligible but deferred", "value": str(len(elig_def)), "note": "Valid option; constrained by budget, cap, or conflict", "tone": "#D97706"},
        {"label": "Needs verification", "value": str(len(needs_ver)), "note": "Blocked until required local evidence is supplied", "tone": "#7C3AED"},
        {"label": "Ineligible", "value": str(len(inelig)), "note": "Does not meet eligibility threshold (not budget-deferred)", "tone": "#64748B"},
        {"label": "Total not funded", "value": str(len(unfunded)), "note": "Transparent accounting of every non-selected option", "tone": "#12324A"},
    ])

    if not unfunded:
        ui.callout("Every candidate project in this scope was funded.", kind="ok")
        return

    for bucket_title, bucket_tone, items, action_kind in (
        ("Eligible but deferred (trade-off under constraints)", "warn", elig_def, "counterfactual"),
        ("Needs local verification (missing evidence)", "simulated", needs_ver, "evidence"),
        ("Ineligible under verified evidence", "neutral", inelig, "none"),
    ):
        if not items:
            continue
        ui.section(bucket_title)
        for p in items:
            with ui.card(f"d3-item-{p['id']}"):
                c1, c2 = st.columns([3.2, 1.2], vertical_alignment="center")
                with c1:
                    pts_badge = ui.badge(f"{p['points']} / 30 pts", "neutral")
                    ui.html(
                        f'<div class="em-project-head"><div class="em-project-name">{p["id"]} · {p["name"]}</div>'
                        f'<div class="em-project-cost">{ui.money(p["cost"], currency=cur, context=context)}</div></div>'
                        f'<div class="em-badges" style="margin-bottom:.35rem">{ui.badge(ui.LEVEL_LABEL[p["level"]], "historical")}'
                        f'{ui.badge(p["eligibility_status"].replace("_", " ").title(), bucket_tone)}'
                        f'{pts_badge}</div>'
                        f'<div class="em-small"><b>Reason:</b> {p["reason"].capitalize()}.</div>'
                    )
                with c2:
                    if action_kind == "counterfactual":
                        if st.button("Explore alternative →", use_container_width=True, key=f"d3_cf_{p['id']}"):
                            navigate(context, "explain_compare", subtab="ec_whynot", em_whynot_project_id=p["id"])
                            st.rerun()
                    elif action_kind == "evidence":
                        if st.button("Add evidence in Planning →", use_container_width=True, key=f"d3_ev_{p['id']}"):
                            st.session_state["wizard_step"] = 2
                            navigate(context, "local_planning")
                            st.rerun()
                    else:
                        st.caption("No counterfactual — ineligible under local facts.")


def _render_sdg12(services, run, cur, context):
    bundle = run["resource_bundle"]
    stock = run["inputs"].get("stock")
    selected = set(run["result"]["selected"])
    supplied = bundle["transferred"] + bundle["purchased"]
    unmet = max(0, bundle["demand"] - supplied)
    avoided_pct = (100 * bundle["transferred"] / bundle["demand"]) if bundle["demand"] else None
    aer_pct = (
        100 * (bundle["all_new_material_cost_bdt"] - bundle["material_cost_bdt"]) / bundle["all_new_material_cost_bdt"]
        if bundle.get("equal_service") and bundle["all_new_material_cost_bdt"]
        else None
    )

    ui.kpis([
        {"label": "Readers demanded", "value": f"{bundle['demand']:,}", "unit": "units", "tone": "#12324A"},
        {"label": "Compatible surplus stock", "value": "UNKNOWN" if stock is None else f"{stock:,}", "note": "Derived strictly from validated asset inventory", "tone": "#2563EB" if stock is not None else "#64748B"},
        {"label": "Reused via transfer (CRUR)", "value": f"{bundle['transferred']:,}", "unit": f"({avoided_pct:.1f}%)" if avoided_pct is not None else "", "note": f"{bundle['purchased']:,} bought new · {unmet:,} unmet", "tone": "#0F766E"},
        {
            "label": "Modelled cost avoidance (AER)",
            "value": f"{aer_pct:.1f}%" if aer_pct is not None else "UNKNOWN",
            "note": f"{cur} {bundle['avoidable_material_cost_bdt']:,} equal-service estimate" if aer_pct is not None else "Equal service required",
            "tone": "#166534",
        },
    ])

    if stock is None:
        ui.callout(
            "No compatible transferable reader inventory is recorded in this institution snapshot. Stock is UNKNOWN, so reuse project A11 cannot be selected until inventory is verified.",
            kind="warn",
            title="Unknown transferable stock",
        )

    left, right = st.columns(2, gap="medium")
    with left:
        fig_cov = go.Figure()
        fig_cov.add_trace(go.Bar(name="Transferred / reused", x=["Reader delivery"], y=[bundle["transferred"]], marker_color=ui.PRIMARY))
        fig_cov.add_trace(go.Bar(name="Purchased new", x=["Reader delivery"], y=[bundle["purchased"]], marker_color="#2563EB"))
        if unmet:
            fig_cov.add_trace(go.Bar(name="Unmet demand", x=["Reader delivery"], y=[unmet], marker_color="#D97706"))
        fig_cov.update_layout(barmode="stack", yaxis_title="Units", xaxis_title=None)
        ui.chart_card(
            fig_cov,
            key="d4-coverage",
            title="How is demand met between reuse and new purchase?",
            subtitle="Safe, compatible stock is transferred before counting new procurement.",
            source=f"Validated snapshot {run.get('registry_snapshot_id', '—')} · SDG 12 circular engine",
            meaning="Stock is never double-counted across projects; if A11 is funded, the exact bundle cost is integrated once into the optimizer.",
            height=320,
        )

    with right:
        if supplied == bundle["demand"]:
            fig_cost = go.Figure(
                go.Bar(
                    x=["Transfer + purchase", "Buy all new"],
                    y=[bundle["material_cost_bdt"], bundle["all_new_material_cost_bdt"]],
                    marker_color=[ui.PRIMARY, "#94A3B8"],
                    text=[f"{cur} {bundle['material_cost_bdt']:,}", f"{cur} {bundle['all_new_material_cost_bdt']:,}"],
                    textposition="outside",
                )
            )
            fig_cost.update_layout(yaxis_title=f"Material cost ({cur})", xaxis_title=None)
            ui.chart_card(
                fig_cost,
                key="d4-cost",
                title="Equal-service material cost comparison",
                subtitle=f"Both options deliver exactly {bundle['demand']:,} compatible readers.",
                source="SDG 12 modelled cost comparison (already included once in A11)",
                meaning="Modelled material cost avoided is an equal-service estimate, not a guaranteed realized saving or carbon claim.",
                height=320,
            )
        else:
            with ui.card("d4-cost-unavail"):
                ui.callout("Equal-service cost comparison is unavailable because supplied units do not match demand.", kind="warn")

    # Repair, sharing & reuse options in current portfolio
    circular_ids = ("A04", "A07", "A11", "A14")
    circ_rows = [p for p in run["problem"]["projects"] if p["id"] in circular_ids]
    if circ_rows:
        with ui.card("d4-circular-table"):
            ui.card_title("Repair, sharing & circular options in this portfolio", "Compares repair-first and shared facilities against costly new replacement.")
            st.dataframe(
                [
                    {
                        "ID": p["id"],
                        "Option": p["name"],
                        "Cost": ui.money(p["cost"], currency=cur, context=context),
                        "Decision": "Selected ✓" if p["id"] in selected else "Not selected",
                        "Eligibility": p["eligibility_status"].replace("_", " ").title(),
                        "Evidence": p["reason"],
                    }
                    for p in circ_rows
                ],
                hide_index=True,
                width="stretch",
            )


def render(services, context):
    if not plan_ready(context):
        ui.page_header("Budget Recommendation", "Your recommended investment plan", "Generate a validated budget plan to inspect the full allocation, funded projects and circular resource effects.")
        render_missing_plan_state(services, context, "Budget Recommendation")
        return

    base_run = context["custom_scenario"]
    run = services.active_run()
    cur = ui.currency_code(context, run)
    u_lbl = ui.unit_label(context)

    badges = [
        ui.status_badge(run.get("scenario_origin", "DEMO")),
        ui.status_badge("OPTIMIZER"),
        ui.badge(run.get("option_label", "Recommended plan"), "ok" if run["result"].get("verified") else "err"),
    ]
    ui.page_header(
        "Budget Recommendation",
        "Your recommended investment plan",
        f"{context.get('plan_name', 'Education plan')} · FY {run['problem'].get('fiscal_year', '—')} · {len(run.get('selected_institution_ids', []))} institutions · {cur} ({u_lbl})",
        badges=badges,
    )

    result = run["result"]
    if result["selected"] is None or not result.get("verified"):
        if result["status"] == "PROTECTED_BUDGET_SHORTFALL":
            ui.callout(
                f"Protected costs exceed the total budget by {ui.money(result['shortfall'], currency=cur, context=context)}. No projects can be funded.",
                kind="err",
                title="Protected budget shortfall",
            )
        else:
            ui.callout(
                f"No feasible portfolio satisfies all hard funding rules (solver status: {result['status']}). Review level minimums or budget envelope in Local Planning.",
                kind="err",
                title="Infeasible constraints",
            )
        if st.button("Adjust budget or rules in Local Planning →", type="primary", key="rec_fix_infeas"):
            st.session_state["wizard_step"] = 4
            navigate(context, "local_planning")
            st.rerun()
        return

    active = subnav("recommendation", SUBTABS)
    if active == "rec_summary":
        _render_summary(services, base_run, run, cur, u_lbl, context)
    elif active == "rec_funded":
        _render_funded(run, cur, u_lbl, context)
    elif active == "rec_deferred":
        _render_deferred(run, cur, u_lbl, context)
    else:
        _render_sdg12(services, run, cur, context)
