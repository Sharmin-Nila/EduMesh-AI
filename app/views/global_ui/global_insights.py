"""B1–B4 · Global Insights: World Choropleth Map, Country Comparison, Challenges & Data Coverage."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import ui
from app.components.header import navigate, subnav
from edumesh import global_data as gd
from edumesh.diagnose import country_profile, fit_lcg

SUBTABS = [
    ("gi_map", "Global Map"),
    ("gi_compare", "Country Comparison"),
    ("gi_challenges", "Education Challenges"),
    ("gi_coverage", "Data Coverage"),
]

SEQ_SCALE = [[0.0, "#CCFBF1"], [0.35, "#2DD4BF"], [0.7, "#0F766E"], [1.0, "#12324A"]]
DIV_SCALE = [[0.0, "#B42318"], [0.3, "#F59E0B"], [0.5, "#F8FAFC"], [0.7, "#2DD4BF"], [1.0, "#1D4ED8"]]


def _extract_clicked_iso(event) -> str | None:
    if not event:
        return None
    selection = getattr(event, "selection", None) or (event.get("selection") if isinstance(event, dict) else None)
    if not selection:
        return None
    points = selection.get("points") if isinstance(selection, dict) else getattr(selection, "points", None)
    if not points:
        return None
    first = points[0]
    if isinstance(first, dict):
        return first.get("location") or (first.get("customdata")[0] if first.get("customdata") else None)
    return None


def _render_map(context):
    catalog = gd.catalog()
    by_id = {row["id"]: row for row in catalog}
    meta = gd.countries()
    all_regions = sorted(meta["region"].dropna().unique().tolist())
    all_incomes = sorted(meta["income_group"].dropna().unique().tolist())

    # Controls card
    with ui.card("gi-map-controls"):
        r1c1, r1c2, r1c3, r1c4 = st.columns([1.4, 2.5, 1.3, 1.5])
        cat_options = ["All categories", *gd.CATEGORIES]
        cat_choice = r1c1.selectbox("Category", cat_options, key="gi_map_category")
        filtered_cat = [row for row in catalog if cat_choice == "All categories" or row["category"] == cat_choice]
        ind_ids = [row["id"] for row in filtered_cat]
        default_ind = st.session_state.get("gi_map_indicator", "lays")
        if default_ind not in ind_ids:
            default_ind = "lays" if "lays" in ind_ids else ind_ids[0]
        ind_id = r1c2.selectbox(
            "Indicator",
            ind_ids,
            index=ind_ids.index(default_ind),
            format_func=lambda i: f"{by_id[i]['label']} ({by_id[i]['unit']})",
            key="gi_map_ind_select",
        )
        st.session_state["gi_map_indicator"] = ind_id
        info = by_id[ind_id]

        year_pairs = gd.years_for(ind_id)
        years = [y for y, _ in year_pairs]
        year_counts = dict(year_pairs)
        best_year = gd.default_year(ind_id)
        mode_label = r1c4.radio(
            "Observation rule",
            ("Same year", "Latest available"),
            horizontal=True,
            key="gi_map_mode",
            help="Same year shows only exact-year observations (no cross-year substitution). Latest available shows the most recent value up to the chosen year.",
        )
        mode = "same" if mode_label == "Same year" else "latest"
        year = r1c3.selectbox(
            "Year" if mode == "same" else "Up to year",
            list(reversed(years)),
            index=list(reversed(years)).index(best_year),
            format_func=lambda y: f"{y} ({year_counts[y]} countries)",
            key=f"gi_map_year_{ind_id}",
        )

        with st.expander("Filter by region or income group"):
            f1, f2, f3 = st.columns([2.5, 2.5, 1.0], vertical_alignment="bottom")
            sel_regions = f1.multiselect("Regions", all_regions, default=[], key="gi_map_regions")
            sel_incomes = f2.multiselect("Income groups", all_incomes, default=[], key="gi_map_incomes")
            if f3.button("Reset filters", use_container_width=True, key="gi_map_reset"):
                st.session_state["gi_map_regions"] = []
                st.session_state["gi_map_incomes"] = []
                st.session_state.pop("gi_selected_iso", None)
                st.rerun()

    df = gd.map_rows(ind_id, year, mode=mode, region=sel_regions or None, income=sel_incomes or None)
    observed = df[df["value"].notna()]
    eligible_n = len(df)
    obs_n = len(observed)
    is_count = info["unit"] in ("persons", "people", "pupils", "articles", "applications")

    # KPI coverage strip
    period_label = f"{year} (exact year)" if mode == "same" else f"Latest ≤ {year} (mixed years)"
    median_val = (
        ui.fmt_number(float(observed["value"].median()), info["decimals"], info["unit"])
        if obs_n >= 3 and not is_count
        else "Not averaged (raw count)" if is_count else "Too few observations"
    )
    ui.kpis([
        {
            "label": "Coverage",
            "value": f"{obs_n} / {eligible_n}",
            "unit": "countries",
            "note": f"{eligible_n - obs_n} countries have no observation (shaded grey)",
            "tone": "#0F766E",
        },
        {
            "label": "Observation period",
            "value": str(year),
            "unit": "exact" if mode == "same" else "mixed ≤",
            "note": period_label,
            "tone": "#2563EB" if mode == "same" else "#D97706",
        },
        {
            "label": "Median across observed",
            "value": median_val,
            "note": "Computed only over nonmissing country observations",
            "tone": "#7C3AED",
        },
        {
            "label": "Data source",
            "value": info["category"],
            "note": info["source"],
            "tone": "#64748B",
        },
    ])

    if mode == "latest":
        ui.callout(
            f"Mixed-year mode active: each country shows its most recent nonmissing observation up to {year}. "
            "Check each country's exact year in hover tooltips and the detail panel before comparing.",
            kind="warn",
            title="Mixed observation years",
        )

    # 70 / 30 split: Map + Country Detail Drawer
    map_col, detail_col = st.columns([2.25, 1.0], gap="medium")

    with map_col:
        with ui.card("gi-world-map"):
            ui.card_title(
                f"{info['label']} across the world",
                f"{info['description']} · Hover or click any country, or search on the right.",
            )
            if obs_n == 0:
                ui.empty_state("🗺️", "No observations match these filters", "Choose another year or clear the region/income filter.")
            else:
                hover_text = [
                    f"<b>{row.country}</b> ({row.country_code})<br>"
                    f"{info['label']}: <b>{ui.fmt_number(row.value, info['decimals'], info['unit'])}</b><br>"
                    f"Observation year: {int(row.year)}<br>"
                    f"Region: {row.region}<br>"
                    f"Source: {info['source']}"
                    for row in observed.itertuples()
                ]
                trace_kwargs = dict(
                    locations=observed["country_code"],
                    z=observed["value"],
                    customdata=np.stack([observed["country_code"], observed["country"]], axis=-1),
                    hovertext=hover_text,
                    hoverinfo="text",
                    marker=dict(line=dict(color="#FFFFFF", width=0.55)),
                    colorbar=dict(title=dict(text=info["unit"], font=dict(size=11)), thickness=13, len=0.72),
                )
                if info["direction"] == "diverging":
                    bound = max(abs(float(observed["value"].min())), abs(float(observed["value"].max())), 1.0)
                    trace_kwargs.update(colorscale=DIV_SCALE, zmid=0, zmin=-bound, zmax=bound)
                else:
                    trace_kwargs.update(colorscale=SEQ_SCALE)

                fig = go.Figure(go.Choropleth(**trace_kwargs))
                fig.update_geos(
                    projection_type="natural earth",
                    showframe=False,
                    showcoastlines=False,
                    showcountries=True,
                    countrycolor="#CBD5E1",
                    showland=True,
                    landcolor="#E2E8F0",
                    showocean=True,
                    oceancolor="#F1F6FA",
                    bgcolor="rgba(0,0,0,0)",
                )
                fig.update_layout(margin=dict(l=0, r=0, t=4, b=0), height=470, uirevision="world")
                event = ui.plot(fig, key=f"gi_choropleth_{ind_id}_{year}_{mode}", height=470, on_select="rerun", selection_mode="points")
                clicked = _extract_clicked_iso(event)
                if clicked and clicked in set(df["country_code"]):
                    st.session_state["gi_selected_iso"] = clicked

            meaning = info["guardrail"] or "Grey countries have no reported observation for the selected year; missing values are never converted to zero."
            ui.source_note(info["source"], period_label, meaning)

    with detail_col:
        with ui.card("gi-country-drawer"):
            ui.card_title("Country detail", "Click the map or search any country/territory")
            code_to_name = dict(zip(df["country_code"], df["country"]))
            options = ["", *sorted(code_to_name, key=lambda c: code_to_name[c])]
            current_iso = st.session_state.get("gi_selected_iso", "")
            if current_iso not in options:
                current_iso = ""
            picked_iso = st.selectbox(
                "Select country or territory",
                options,
                index=options.index(current_iso),
                format_func=lambda c: "— Choose a country —" if c == "" else f"{code_to_name[c]} ({c})",
                key="gi_country_picker",
                label_visibility="collapsed",
            )
            if picked_iso != current_iso:
                st.session_state["gi_selected_iso"] = picked_iso

            if not picked_iso:
                ui.html(
                    '<div class="em-small" style="margin:.4rem 0 .7rem">Select any country on the map or from the search menu above to inspect its latest values, historical trend, and regional peer comparison.</div>'
                )
                top3 = observed.nlargest(3, "value") if obs_n else pd.DataFrame()
                low3 = observed.nsmallest(3, "value") if obs_n else pd.DataFrame()
                if not top3.empty:
                    st.caption("Highest observed in current filter")
                    for r in top3.itertuples():
                        st.markdown(f"- **{r.country}** · `{ui.fmt_number(r.value, info['decimals'], info['unit'])}` ({int(r.year)})")
                if not low3.empty and obs_n > 3:
                    st.caption("Lowest observed in current filter")
                    for r in low3.itertuples():
                        st.markdown(f"- **{r.country}** · `{ui.fmt_number(r.value, info['decimals'], info['unit'])}` ({int(r.year)})")
            else:
                row = df[df["country_code"].eq(picked_iso)].iloc[0]
                ui.html(
                    f'<div class="em-country"><h3>{row["country"]}</h3>{ui.badge(picked_iso, "neutral")}</div>'
                    f'<div class="em-badges" style="margin-bottom:.55rem">{ui.badge(row["region"], "historical")}'
                    f'{ui.badge(row["income_group"], "neutral")}</div>'
                )
                if pd.notna(row["value"]):
                    obs_yr = int(row["year"])
                    val_str = ui.fmt_number(float(row["value"]), info["decimals"], info["unit"])
                    peer = None if is_count else gd.peer_median(ind_id, obs_yr, picked_iso, group="region")
                    peer_note = (
                        f"{peer['group']} median ({obs_yr}, n={peer['n']}): {ui.fmt_number(peer['median'], info['decimals'], info['unit'])}"
                        if peer
                        else f"Observed in {obs_yr} · {info['source']}"
                    )
                    ui.html(
                        f'<div class="em-kpi" style="--tone:#0F766E;margin:.3rem 0 .65rem">'
                        f'<div class="em-kpi-label">{info["label"]}</div>'
                        f'<div class="em-kpi-value" style="font-size:1.45rem">{val_str}</div>'
                        f'<div class="em-kpi-note">{peer_note}</div></div>'
                    )
                else:
                    ui.callout(f"No observation reported for {row['country']} in {period_label}.", kind="note")

                # Mini trend chart
                series = gd.country_series(picked_iso, ind_id)
                if len(series) >= 2:
                    tfig = go.Figure(
                        go.Scatter(
                            x=series["year"],
                            y=series["value"],
                            mode="lines+markers",
                            line=dict(color=ui.PRIMARY, width=2.4),
                            marker=dict(size=6, color=ui.PRIMARY),
                            connectgaps=False,
                            hovertemplate="%{x}: %{y:,.2f}<extra></extra>",
                        )
                    )
                    tfig.update_layout(
                        height=155,
                        margin=dict(l=4, r=4, t=10, b=4),
                        xaxis=dict(title=None, tickfont=dict(size=10)),
                        yaxis=dict(title=None, tickfont=dict(size=10)),
                        showlegend=False,
                    )
                    ui.plot(tfig, key=f"gi_spark_{picked_iso}_{ind_id}", height=155)
                elif len(series) == 1:
                    st.caption(f"Only one historical observation ({int(series.iloc[0]['year'])}).")

                # 2x2 snapshot of core education dimensions
                latest = gd.latest_values(picked_iso)
                snap_items = [
                    ("Learning (LAYS)", "lays", 2, "yrs"),
                    ("Secondary NER", "secondary_ner_avg", 1, "%"),
                    ("Gender gap", "secondary_gender_gap", 1, "pp"),
                    ("Ed. spend / GDP", "education_spending_gdp", 2, "%"),
                ]
                cells = []
                for lbl, key_id, dec, u in snap_items:
                    if key_id in latest:
                        v, y = latest[key_id]
                        v_txt = f"{v:+.{dec}f} {u}" if key_id == "secondary_gender_gap" else f"{v:.{dec}f} {u}"
                        cells.append(f"<div><b>{lbl}</b><span>{v_txt}</span><em>{y}</em></div>")
                    else:
                        cells.append(f"<div><b>{lbl}</b><span>No data</span></div>")
                ui.html(f'<div class="em-mini">{"".join(cells)}</div>')

                # Add to comparison button
                comp = list(st.session_state.get("em_compare_countries", []))
                already = picked_iso in comp
                b1, b2 = st.columns(2)
                if b1.button(
                    "Added ✓" if already else "+ Compare",
                    disabled=already or len(comp) >= 6,
                    use_container_width=True,
                    key=f"gi_add_cmp_{picked_iso}",
                ):
                    comp.append(picked_iso)
                    st.session_state["em_compare_countries"] = comp
                    st.rerun()
                if b2.button("Open Compare →", type="primary", use_container_width=True, key=f"gi_open_cmp_{picked_iso}"):
                    if picked_iso not in comp and len(comp) < 6:
                        comp.append(picked_iso)
                        st.session_state["em_compare_countries"] = comp
                    navigate(context, "global_insights", subtab="gi_compare")
                    st.rerun()

    # Full table + CSV download below map
    with st.expander(f"View all {eligible_n} countries as a table & export CSV"):
        export_df = df[["country_code", "country", "region", "income_group", "year", "value", "status"]].rename(
            columns={
                "country_code": "ISO3",
                "country": "Country",
                "region": "Region",
                "income_group": "Income group",
                "year": "Observation year",
                "value": f"{info['label']} ({info['unit']})",
                "status": "Status",
            }
        ).sort_values(f"{info['label']} ({info['unit']})", ascending=False, na_position="last")
        st.dataframe(export_df, hide_index=True, width="stretch")
        st.download_button(
            "Download filtered CSV",
            export_df.to_csv(index=False),
            file_name=f"edumesh-global-{ind_id}-{year}-{mode}.csv",
            mime="text/csv",
            key="gi_map_csv",
        )


def _render_compare(context):
    catalog = gd.catalog()
    by_id = {row["id"]: row for row in catalog}
    meta = gd.countries().sort_values("country")
    code_to_name = dict(zip(meta["country_code"], meta["country"]))

    with ui.card("gi-cmp-controls"):
        c1, c2, c3 = st.columns([2.6, 2.0, 1.4], vertical_alignment="bottom")
        selected = st.session_state.get("em_compare_countries", [])
        picked = c1.multiselect(
            "Select 2 to 6 countries to compare",
            list(code_to_name),
            default=[c for c in selected if c in code_to_name],
            max_selections=6,
            format_func=lambda c: f"{code_to_name[c]} ({c})",
            key="gi_cmp_multiselect",
        )
        st.session_state["em_compare_countries"] = picked

        ind_ids = [row["id"] for row in catalog]
        ind_id = c2.selectbox(
            "Indicator",
            ind_ids,
            index=ind_ids.index("lays") if "lays" in ind_ids else 0,
            format_func=lambda i: f"{by_id[i]['label']} ({by_id[i]['unit']})",
            key="gi_cmp_ind",
        )
        if c3.button("Load access & learning example", use_container_width=True, key="gi_cmp_example"):
            st.session_state["em_compare_countries"] = ["BGD", "NER", "IND", "FIN"]
            st.session_state.pop("gi_cmp_multiselect", None)
            st.rerun()

    if not picked:
        ui.empty_state(
            "⚖️",
            "Choose countries to compare",
            "Select 2 to 6 countries above, add countries from the Global Map, or click 'Load access & learning example' to explore a historical comparison.",
        )
        return

    info = by_id[ind_id]
    year_mode = st.radio(
        "Comparison period",
        ("Latest available per country (mixed years labeled)", "Single common year"),
        horizontal=True,
        key="gi_cmp_mode",
    )

    obs = gd.observations()
    sub = obs[obs["indicator_id"].eq(ind_id) & obs["country_code"].isin(picked)]

    if year_mode.startswith("Single"):
        avail_years = sorted(sub["year"].unique().tolist(), reverse=True)
        if not avail_years:
            ui.callout("None of the selected countries have observations for this indicator.", kind="warn")
            return
        common_year = st.selectbox("Select year", avail_years, key="gi_cmp_year")
        snap = sub[sub["year"].eq(common_year)]
        period_note = f"{common_year} (same year)"
    else:
        snap = sub.sort_values("year").drop_duplicates("country_code", keep="last")
        period_note = "Latest available per country (mixed years)"

    snap_map = {r.country_code: (float(r.value), int(r.year)) for r in snap.itertuples()}

    # Two charts side by side: Grouped bar + Historical trend
    left, right = st.columns(2, gap="medium")
    with left:
        bar_rows = []
        for c in picked:
            val, yr = snap_map.get(c, (None, None))
            bar_rows.append({"Country": code_to_name[c], "ISO3": c, "Value": val, "Year": yr or "No data"})
        bar_df = pd.DataFrame(bar_rows)
        valid_bars = bar_df[bar_df["Value"].notna()]
        fig_bar = go.Figure()
        if not valid_bars.empty:
            fig_bar.add_trace(
                go.Bar(
                    x=valid_bars["Country"],
                    y=valid_bars["Value"],
                    marker_color=ui.CHART[: len(valid_bars)],
                    text=[f"{ui.fmt_number(v, info['decimals'])} ({y})" for v, y in zip(valid_bars["Value"], valid_bars["Year"])],
                    textposition="outside",
                    cliponaxis=False,
                )
            )
            fig_bar.update_layout(yaxis_title=info["unit"], xaxis_title=None)
        ui.chart_card(
            fig_bar,
            key="gi-cmp-bar",
            title=f"How do selected countries compare on {info['label']}?",
            subtitle=period_note,
            source=info["source"],
            period=period_note,
            meaning=info["guardrail"] or "Exact observation year is printed on every bar; countries with no observation are omitted from the bars and listed in the table.",
            height=340,
            table=bar_df,
        )

    with right:
        fig_trend = go.Figure()
        for idx, c in enumerate(picked):
            s = gd.country_series(c, ind_id)
            if not s.empty:
                fig_trend.add_trace(
                    go.Scatter(
                        x=s["year"],
                        y=s["value"],
                        name=code_to_name[c],
                        mode="lines+markers",
                        line=dict(width=2.5, color=ui.CHART[idx % len(ui.CHART)]),
                        marker=dict(size=6),
                        connectgaps=False,
                    )
                )
        fig_trend.update_layout(yaxis_title=info["unit"], xaxis_title="Year")
        ui.chart_card(
            fig_trend,
            key="gi-cmp-trend",
            title=f"Historical trend · {info['label']}",
            subtitle="Gaps represent years with no observation; values are never interpolated.",
            source=info["source"],
            period=f"{info['first_year']}–{info['last_year']}",
            height=340,
        )

    # LCG Benchmark Scatter + Country Profile Screening Table
    bench_summary, bench_df = fit_lcg()
    c_left, c_right = st.columns([1.35, 1.0], gap="medium")
    with c_left:
        others = bench_df[~bench_df["country_code"].isin(picked)]
        sel_pts = bench_df[bench_df["country_code"].isin(picked)]
        xs = np.linspace(0, 100, 50)
        ys = bench_summary["intercept"] + bench_summary["slope"] * xs
        fig_lcg = go.Figure()
        fig_lcg.add_trace(
            go.Scatter(
                x=others["secondary_ner"],
                y=others["lays"],
                mode="markers",
                name=f"Other cohort countries ({len(others)})",
                marker=dict(color="#CBD5E1", size=7, line=dict(color="#94A3B8", width=0.6)),
                text=others["country"],
                hovertemplate="<b>%{text}</b><br>Secondary NER: %{x:.1f}%<br>LAYS: %{y:.2f} yrs<extra></extra>",
            )
        )
        fig_lcg.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="lines",
                name="Historical OLS benchmark",
                line=dict(color="#64748B", dash="dash", width=2),
                hoverinfo="skip",
            )
        )
        if not sel_pts.empty:
            fig_lcg.add_trace(
                go.Scatter(
                    x=sel_pts["secondary_ner"],
                    y=sel_pts["lays"],
                    mode="markers+text",
                    name="Selected countries",
                    text=sel_pts["country"],
                    textposition="top center",
                    marker=dict(color=ui.PRIMARY, size=13, line=dict(color="#fff", width=2)),
                    hovertemplate="<b>%{text}</b><br>Secondary NER: %{x:.1f}%<br>LAYS: %{y:.2f} yrs<extra></extra>",
                )
            )
        fig_lcg.update_layout(xaxis_title="Secondary net enrolment (%)", yaxis_title="Learning-adjusted years (LAYS)")
        ui.chart_card(
            fig_lcg,
            key="gi-cmp-lcg",
            title="Learning-adjusted schooling vs secondary enrolment (LCG benchmark)",
            subtitle=f"Fitted across {bench_summary['sample']} countries with both historical series (R² = {bench_summary['r_squared']:.2f}).",
            source="Supplied challenge extracts (LAYS + gender enrolment)",
            period="Mixed historical years (2013–2020)",
            meaning="Points below the dashed line have fewer learning-adjusted years than the historical enrolment average. This is descriptive context, not a causal budget claim.",
            height=360,
        )

    with c_right:
        # Paired female vs male secondary enrolment
        prof_rows = []
        fm_rows = []
        for c in picked:
            p = country_profile(c)
            prof_rows.append({
                "Country": code_to_name[c],
                "LAYS": round(p["lays"], 2) if p["lays"] is not None else None,
                "LAYS yr": p["lays_year"] or "—",
                "Sec. NER (%)": round(p["secondary_ner"], 1) if p["secondary_ner"] is not None else None,
                "LCG (yrs)": round(p["lcg_years"], 2) if p["lcg_years"] is not None else None,
                "Gender gap (pp)": round(p["gender_gap_pp"], 1) if p["gender_gap_pp"] is not None else None,
                "Learning flag": p["flags"]["learning"],
                "Equity flag": p["flags"]["equity"],
            })
            if p["secondary_ner_female"] is not None and p["secondary_ner_male"] is not None:
                fm_rows.append({"Country": code_to_name[c], "Female": p["secondary_ner_female"], "Male": p["secondary_ner_male"]})
        fig_fm = go.Figure()
        if fm_rows:
            fmdf = pd.DataFrame(fm_rows)
            fig_fm.add_trace(go.Bar(name="Female", x=fmdf["Country"], y=fmdf["Female"], marker_color="#7C3AED"))
            fig_fm.add_trace(go.Bar(name="Male", x=fmdf["Country"], y=fmdf["Male"], marker_color="#2563EB"))
            fig_fm.update_layout(barmode="group", yaxis_title="Secondary NER (%)", xaxis_title=None)
        ui.chart_card(
            fig_fm,
            key="gi-cmp-gender",
            title="Secondary net enrolment by sex",
            subtitle="Same-year paired female and male rates (purple = female, blue = male).",
            source="Supplied gender enrolment extract",
            period="Latest paired year ≤ 2020",
            meaning="Comparing female and male rates side-by-side highlights both access level and direction of any gender gap.",
            height=360,
        )

    # Full comparison table & export
    prof_df = pd.DataFrame(prof_rows)
    with ui.card("gi-cmp-table"):
        ui.card_title("Country screening summary & observation years", "Missing values remain blank or UNKNOWN — never converted to zero.")
        st.dataframe(prof_df, hide_index=True, width="stretch")
        st.download_button(
            "Download comparison CSV",
            prof_df.to_csv(index=False),
            file_name="edumesh-country-comparison.csv",
            mime="text/csv",
            key="gi_cmp_csv",
        )


def _render_challenges(context):
    domain = st.segmented_control(
        "Challenge domain",
        ("Access & retention", "Learning & equity", "Spending composition", "Teachers & skills", "Research & innovation"),
        default="Learning & equity",
        key="gi_challenge_domain",
    ) or "Learning & equity"

    left, right = st.columns([1.8, 1.0], gap="medium")

    if domain == "Learning & equity":
        _, bench_df = fit_lcg()
        flagged = int(bench_df["lcg_years"].le(-1.0).sum())
        not_flagged = int(bench_df["lcg_years"].gt(-1.0).sum())
        unknown = len(gd.countries()) - len(bench_df)
        ui.kpis([
            {"label": "Flagged (LCG ≤ −1 yr)", "value": str(flagged), "unit": "countries", "note": "Learning below historical enrolment benchmark", "tone": "#B42318"},
            {"label": "Not flagged", "value": str(not_flagged), "unit": "countries", "note": "Within or above −1.0 year threshold", "tone": "#166534"},
            {"label": "Unknown / missing", "value": str(unknown), "unit": "countries", "note": "Missing paired LAYS or secondary NER", "tone": "#64748B"},
            {"label": "Comparable cohort", "value": str(len(bench_df)), "unit": "countries", "note": "Mixed historical years (2013–2020)", "tone": "#2563EB"},
        ])
        with left:
            worst = bench_df.nsmallest(12, "lcg_years").sort_values("lcg_years")
            fig = go.Figure(
                go.Bar(
                    x=worst["lcg_years"],
                    y=worst["country"],
                    orientation="h",
                    marker_color=["#B42318" if v <= -1 else "#D97706" for v in worst["lcg_years"]],
                    text=[f"{v:+.2f} yrs" for v in worst["lcg_years"]],
                    textposition="outside",
                )
            )
            fig.update_layout(xaxis_title="Learning gap vs benchmark (years)", yaxis_title=None)
            ui.chart_card(
                fig,
                key="gi-ch-lcg",
                title="Countries furthest below the historical learning benchmark",
                subtitle="Largest negative residuals in the 88-country historical cohort.",
                source="Supplied challenge extracts (LAYS & gender enrolment)",
                period="Mixed historical years (2013–2020)",
                meaning="A large negative LCG flags learning quality for closer local inspection; it is not a direct measure of expenditure waste.",
                height=380,
            )
        next_steps = (
            "Check local primary foundational proficiency, teacher training coverage, and practical instruction hours in your institutions.",
            "Do not infer a specific school's classroom need from a country-level LCG residual.",
        )

    elif domain == "Access & retention":
        df_oos = gd.map_rows("out_of_school_total", 2019, mode="latest")
        obs = df_oos[df_oos["value"].notna()]
        df_comp = gd.map_rows("lower_secondary_completion", 2023, mode="latest")
        comp_obs = df_comp[df_comp["value"].notna()]
        below_70 = int(comp_obs["value"].lt(70).sum())
        ui.kpis([
            {"label": "Completion < 70%", "value": str(below_70), "unit": "countries", "note": "Lower-secondary completion below 70%", "tone": "#D97706"},
            {"label": "Completion ≥ 70%", "value": str(len(comp_obs) - below_70), "unit": "countries", "note": "Observed in latest WDI data ≤ 2023", "tone": "#166534"},
            {"label": "Unknown completion", "value": str(len(df_comp) - len(comp_obs)), "unit": "countries", "note": "No reported completion observation", "tone": "#64748B"},
            {"label": "OOS count coverage", "value": str(len(obs)), "unit": "countries", "note": "Latest primary + secondary count ≤ 2019", "tone": "#2563EB"},
        ])
        with left:
            reg_med = comp_obs.groupby("region")["value"].agg(["median", "count"]).reset_index().sort_values("median")
            fig = go.Figure(
                go.Bar(
                    x=reg_med["median"],
                    y=reg_med["region"],
                    orientation="h",
                    marker_color=ui.PRIMARY,
                    text=[f"{m:.1f}% (n={n})" for m, n in zip(reg_med["median"], reg_med["count"])],
                    textposition="outside",
                    cliponaxis=False,
                )
            )
            fig.update_layout(xaxis_title="Regional median lower-secondary completion (%)", yaxis_title=None, margin=dict(l=8, r=70, t=16, b=8))
            ui.chart_card(
                fig,
                key="gi-ch-access",
                title="Where is lower-secondary completion lowest across regions?",
                subtitle="Regional medians computed over nonmissing country observations (latest ≤ 2023).",
                source="World Bank WDI",
                period="Latest available ≤ 2023 (mixed years)",
                meaning="Regional gaps guide where to verify safe seats, catchment demand, and secondary retention locally.",
                height=380,
            )
        next_steps = (
            "Verify school-age demand against safe functional seats (SSC & SG) for every institution before proposing new construction.",
            "Check whether existing classrooms or shift schedules are underutilized (IUR) before building new rooms.",
        )

    elif domain == "Spending composition":
        df_gdp = gd.map_rows("education_spending_gdp", 2023, mode="latest")
        obs_gdp = df_gdp[df_gdp["value"].notna()]
        df_cur = gd.map_rows("current_education_spending", 2023, mode="latest")
        obs_cur = df_cur[df_cur["value"].notna()]
        below_4 = int(obs_gdp["value"].lt(4.0).sum())
        high_cur = int(obs_cur["value"].ge(85.0).sum())
        ui.kpis([
            {"label": "Spending < 4% GDP", "value": str(below_4), "unit": "countries", "note": "Below the UNESCO 4% GDP reference range", "tone": "#D97706"},
            {"label": "Spending ≥ 4% GDP", "value": str(len(obs_gdp) - below_4), "unit": "countries", "note": "Observed in WDI latest ≤ 2023", "tone": "#166534"},
            {"label": "Recurrent ≥ 85%", "value": str(high_cur), "unit": "countries", "note": "High current share leaves tighter capital room", "tone": "#7C3AED"},
            {"label": "Unknown spend/GDP", "value": str(len(df_gdp) - len(obs_gdp)), "unit": "countries", "note": "Missing expenditure data stays unknown", "tone": "#64748B"},
        ])
        with left:
            merged = obs_gdp[["country_code", "country", "region", "value"]].merge(
                obs_cur[["country_code", "value"]], on="country_code", suffixes=("_gdp", "_cur")
            )
            fig = go.Figure(
                go.Scatter(
                    x=merged["value_gdp"],
                    y=merged["value_cur"],
                    mode="markers",
                    text=merged["country"],
                    marker=dict(color=ui.PRIMARY, size=8, opacity=0.78),
                    hovertemplate="<b>%{text}</b><br>Spend/GDP: %{x:.2f}%<br>Current share: %{y:.1f}%<extra></extra>",
                )
            )
            fig.add_vline(x=4.0, line_dash="dash", line_color="#94A3B8")
            fig.update_layout(xaxis_title="Education expenditure (% of GDP)", yaxis_title="Current (recurrent) share of spending (%)")
            ui.chart_card(
                fig,
                key="gi-ch-spend",
                title="Total education spending vs recurrent (salary-heavy) share",
                subtitle=f"{len(merged)} countries with both indicators (latest ≤ 2023).",
                source="World Bank WDI",
                period="Latest available ≤ 2023 (mixed years)",
                meaning="When recurrent expenditure takes 85%+ of the budget, protecting salaries while maximizing every unit of flexible capital is critical.",
                height=380,
            )
        next_steps = (
            "Lock verified payroll, commitments and emergency reserve before computing available flexible project funds.",
            "Compare repair, sharing, and circular reuse options (SDG 12) whenever capital space is tight.",
        )

    elif domain == "Teachers & skills":
        df_ptr = gd.map_rows("primary_pupil_teacher_ratio", 2023, mode="latest")
        obs_ptr = df_ptr[df_ptr["value"].notna()]
        df_tr = gd.map_rows("primary_trained_teachers", 2023, mode="latest")
        obs_tr = df_tr[df_tr["value"].notna()]
        over_40 = int(obs_ptr["value"].gt(40).sum())
        ui.kpis([
            {"label": "Primary PTR > 40", "value": str(over_40), "unit": "countries", "note": "More than 40 pupils per primary teacher", "tone": "#B42318"},
            {"label": "Primary PTR ≤ 40", "value": str(len(obs_ptr) - over_40), "unit": "countries", "note": "Observed in WDI latest ≤ 2023", "tone": "#166534"},
            {"label": "Trained teachers < 80%", "value": str(int(obs_tr["value"].lt(80).sum())), "unit": "countries", "note": "National training standards vary", "tone": "#D97706"},
            {"label": "Unknown PTR", "value": str(len(df_ptr) - len(obs_ptr)), "unit": "countries", "note": "Missing values not filled", "tone": "#64748B"},
        ])
        with left:
            by_inc = obs_ptr.groupby("income_group")["value"].agg(["median", "count"]).reset_index().sort_values("median")
            fig = go.Figure(
                go.Bar(
                    x=by_inc["median"],
                    y=by_inc["income_group"],
                    orientation="h",
                    marker_color="#2563EB",
                    text=[f"{m:.1f} (n={n})" for m, n in zip(by_inc["median"], by_inc["count"])],
                    textposition="outside",
                )
            )
            fig.update_layout(xaxis_title="Median primary pupils per teacher", yaxis_title=None)
            ui.chart_card(
                fig,
                key="gi-ch-teachers",
                title="Primary pupil-to-teacher ratio by income group",
                subtitle="National headcount ratios; local school FTE ratios belong in Local Planning.",
                source="World Bank WDI",
                period="Latest available ≤ 2023 (mixed years)",
                meaning="High pupil-teacher ratios point toward teacher support and workload verification at the institution level.",
                height=380,
            )
        next_steps = (
            "Enter verified teacher FTE and practical hours delivered vs scheduled (PCDR) in Local Planning Step 3 & 4.",
            "National TVET counts cannot proxy delivered practical lab hours in a specific institute.",
        )

    else:  # Research & innovation
        df_rd = gd.map_rows("rd_spending_gdp", 2023, mode="latest")
        obs_rd = df_rd[df_rd["value"].notna()]
        df_res = gd.map_rows("researchers_per_million", 2023, mode="latest")
        obs_res = df_res[df_res["value"].notna()]
        ui.kpis([
            {"label": "R&D < 0.5% GDP", "value": str(int(obs_rd["value"].lt(0.5).sum())), "unit": "countries", "note": "Low national R&D intensity", "tone": "#D97706"},
            {"label": "R&D ≥ 0.5% GDP", "value": str(int(obs_rd["value"].ge(0.5).sum())), "unit": "countries", "note": "Observed in WDI latest ≤ 2023", "tone": "#166534"},
            {"label": "Researchers observed", "value": str(len(obs_res)), "unit": "countries", "note": "Researchers per million people", "tone": "#2563EB"},
            {"label": "Unknown R&D/GDP", "value": str(len(df_rd) - len(obs_rd)), "unit": "countries", "note": "Missing values remain unknown", "tone": "#64748B"},
        ])
        with left:
            top_rd = obs_rd.nlargest(12, "value").sort_values("value")
            fig = go.Figure(
                go.Bar(
                    x=top_rd["value"],
                    y=top_rd["country"],
                    orientation="h",
                    marker_color="#7C3AED",
                    text=[f"{v:.2f}%" for v in top_rd["value"]],
                    textposition="outside",
                )
            )
            fig.update_layout(xaxis_title="National R&D expenditure (% of GDP)", yaxis_title=None)
            ui.chart_card(
                fig,
                key="gi-ch-rd",
                title="Highest national R&D expenditure (% of GDP)",
                subtitle="National macro context — separate from individual university research expenditure (RIR).",
                source="World Bank WDI",
                period="Latest available ≤ 2023 (mixed years)",
                meaning="University research grants require verified university expenditure and grant-readiness records, never national R&D ratios alone.",
                height=380,
            )
        next_steps = (
            "Record actual university research spending, total expenditure, and industry-partner readiness in Local Planning.",
            "Keep national R&D context strictly separate from institutional research share (RIR) and industry collaboration (UICR).",
        )

    with right:
        with ui.card("gi-ch-next", soft=True):
            ui.card_title("From screening to local action", "National patterns raise questions; local records unlock investments.")
            for step in next_steps:
                st.markdown(f"- {step}")
            st.divider()
            st.markdown("**SDG 12 circular check:** Before purchasing new learning materials or replacing labs, EduMesh checks whether inspected facilities can be repaired and whether safe, compatible surplus stock can be transferred.")
            st.write("")
            if st.button("Start a local assessment →", type="primary", use_container_width=True, key="gi_ch_start_local"):
                st.session_state["wizard_step"] = 0
                navigate(context, "local_planning")
                st.rerun()


def _render_coverage(context):
    cov = gd.coverage_summary()
    catalog = gd.catalog()

    ui.kpis([
        {"label": "Eligible geographies", "value": str(cov["eligible_geographies"]), "note": "Countries & territories (aggregates excluded)", "tone": "#0F766E"},
        {"label": "Indicators loaded", "value": str(cov["indicators"]), "note": "Challenge extracts + WDI + HCI+", "tone": "#2563EB"},
        {"label": "Valid observations", "value": f"{cov['observations']:,}", "note": "Nonmissing country-year rows only", "tone": "#7C3AED"},
        {"label": "Latest year", "value": str(cov["last_year"]), "note": f"Earliest observation: {cov['first_year']}", "tone": "#D97706"},
    ])

    f1, f2 = st.columns([2, 1.2])
    query = f1.text_input("Search indicators", placeholder="Example: completion, spending, LAYS, teacher", key="gi_cov_q").strip().lower()
    cat_pick = f2.selectbox("Category", ["All", *gd.CATEGORIES], key="gi_cov_cat")

    # Coverage heatmap (2010-2025)
    heat = gd.coverage_heatmap(category=None if cat_pick == "All" else cat_pick, start=2010)
    if not heat.empty:
        fig_h = go.Figure(
            go.Heatmap(
                z=heat.values,
                x=[str(c) for c in heat.columns],
                y=heat.index.tolist(),
                colorscale=[[0.0, "#F1F5F9"], [0.01, "#CCFBF1"], [0.5, "#14B8A6"], [1.0, "#0F766E"]],
                colorbar=dict(title="Countries", thickness=13),
                hovertemplate="<b>%{y}</b><br>Year %{x}: %{z} countries<extra></extra>",
            )
        )
        fig_h.update_layout(height=max(320, min(680, 26 * len(heat) + 90)), xaxis_title="Year", yaxis_title=None)
        ui.chart_card(
            fig_h,
            key="gi-cov-heatmap",
            title="Where do real observations exist across 2010–2025?",
            subtitle="Cell intensity shows how many countries report a valid nonmissing value in each year.",
            source="Normalized global catalog (Challenge extracts + World Bank WDI + HCI+)",
            period="2010–2025",
            meaning="Light cells indicate genuine reporting gaps in global sources — EduMesh preserves gaps instead of fabricating missing years.",
            height=max(320, min(680, 26 * len(heat) + 90)),
        )

    shown = [
        row
        for row in catalog
        if (cat_pick == "All" or row["category"] == cat_pick)
        and (not query or query in f"{row['label']} {row['id']} {row['category']} {row['source']}".lower())
    ]
    inv_df = pd.DataFrame([
        {
            "Indicator": r["label"],
            "Category": r["category"],
            "Unit": r["unit"],
            "Countries": r["countries"],
            "Observations": r["observations"],
            "Years": f"{r['first_year']}–{r['last_year']}",
            "Source": r["source"],
        }
        for r in shown
    ])
    with ui.card("gi-cov-table"):
        ui.card_title(f"Indicator inventory ({len(inv_df)} of {len(catalog)})", "Every series available in Global Insights.")
        st.dataframe(inv_df, hide_index=True, width="stretch")
        st.download_button(
            "Download coverage inventory CSV",
            inv_df.to_csv(index=False),
            file_name="edumesh-data-coverage.csv",
            mime="text/csv",
            key="gi_cov_csv",
        )


def render(services, context):
    ui.page_header(
        "Global Insights",
        "Explore education systems across the world",
        "Inspect real historical observations across 217 countries and 49 indicators — no budget or upload required.",
        badges=[ui.status_badge("HISTORICAL"), ui.badge("No login required", "neutral")],
    )
    active = subnav("global_insights", SUBTABS)
    if active == "gi_map":
        _render_map(context)
    elif active == "gi_compare":
        _render_compare(context)
    elif active == "gi_challenges":
        _render_challenges(context)
    else:
        _render_coverage(context)
