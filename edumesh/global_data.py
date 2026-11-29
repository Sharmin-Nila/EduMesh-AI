"""Global, all-country historical indicator layer for the public Global Insights module.

Observations come from three local, documented sources:

* the four supplied challenge CSV extracts (``data/raw``),
* the downloaded World Bank WDI long table (``data/external/wdi``),
* the World Bank HCI+ panel (``data/external/official_files``).

Only country/territory codes listed in the WDI country metadata are kept for the
map; regional and income aggregates are excluded from the country layer. Missing
values stay missing — nothing is interpolated, filled or converted to zero.
"""

from __future__ import annotations

from functools import lru_cache

import pandas as pd

from edumesh.data import EXTERNAL, challenge_frames, country_metadata

WDI_URL = "https://data.worldbank.org/indicator/{code}"
HCI_URL = "https://www.worldbank.org/en/publication/human-capital"
CHALLENGE = "Supplied challenge extract (Our World in Data / UIS / World Bank)"

CATEGORIES = (
    "Access", "Learning", "Equity", "Investment", "Teachers",
    "Skills & labour", "Research", "Human capital", "Context",
)

# id: (label, category, unit, decimals, direction, description, guardrail)
_WDI = {
    "primary_completion": ("Primary completion rate", "Access", "% of relevant age group", 1, "higher",
                           "Share of children of official graduation age completing the last grade of primary.",
                           "Gross intake-based ratio; can exceed 100%."),
    "lower_secondary_completion": ("Lower-secondary completion rate", "Access", "% of relevant age group", 1, "higher",
                                   "Completion of the last grade of lower-secondary education.",
                                   "Gross intake-based ratio; can exceed 100%."),
    "primary_enrolment_net": ("Primary net enrolment", "Access", "%", 1, "higher",
                              "Children of official primary age enrolled in primary education.",
                              "Net and gross ratios are not interchangeable."),
    "secondary_enrolment_net": ("Secondary net enrolment", "Access", "%", 1, "higher",
                                "Adolescents of official secondary age enrolled in secondary education.",
                                "Net and gross ratios are not interchangeable."),
    "tertiary_enrolment_gross": ("Tertiary gross enrolment", "Access", "%", 1, "higher",
                                 "Tertiary enrolment regardless of age, relative to the five-year post-secondary cohort.",
                                 "Gross ratio; not a completion or quality measure."),
    "education_spending_gdp": ("Education spending (% of GDP)", "Investment", "% of GDP", 2, "neutral",
                               "Government expenditure on education as a share of GDP.",
                               "Broad composition; not direct construction spending or efficiency."),
    "education_spending_govt": ("Education share of government spending", "Investment", "% of govt. spending", 2, "neutral",
                                "Education as a share of total general government expenditure.",
                                "Higher is not automatically better; context matters."),
    "current_education_spending": ("Current share of education spending", "Investment", "% of education spending", 1, "neutral",
                                   "Recurrent (mostly salaries) share of public institution expenditure.",
                                   "A high share leaves less room for capital investment."),
    "primary_expenditure_share": ("Primary share of education budget", "Investment", "% of education spending", 1, "neutral",
                                  "Share of government education expenditure going to primary.", ""),
    "secondary_expenditure_share": ("Secondary share of education budget", "Investment", "% of education spending", 1, "neutral",
                                    "Share of government education expenditure going to secondary.", ""),
    "tertiary_expenditure_share": ("Tertiary share of education budget", "Investment", "% of education spending", 1, "neutral",
                                   "Share of government education expenditure going to tertiary.", ""),
    "primary_spending_per_student": ("Primary spending per student", "Investment", "% of GDP per capita", 1, "neutral",
                                     "Government spending per primary student relative to GDP per capita.", ""),
    "secondary_spending_per_student": ("Secondary spending per student", "Investment", "% of GDP per capita", 1, "neutral",
                                       "Government spending per secondary student relative to GDP per capita.", ""),
    "tertiary_spending_per_student": ("Tertiary spending per student", "Investment", "% of GDP per capita", 1, "neutral",
                                      "Government spending per tertiary student relative to GDP per capita.", ""),
    "primary_pupil_teacher_ratio": ("Primary pupils per teacher", "Teachers", "pupils per teacher", 1, "lower",
                                    "Average number of primary pupils per teacher.", "Head-count based; not class size."),
    "secondary_pupil_teacher_ratio": ("Secondary pupils per teacher", "Teachers", "pupils per teacher", 1, "lower",
                                      "Average number of secondary pupils per teacher.", "Head-count based; not class size."),
    "primary_trained_teachers": ("Trained primary teachers", "Teachers", "% of teachers", 1, "higher",
                                 "Primary teachers with the minimum required training.", "National standards differ."),
    "secondary_trained_teachers": ("Trained secondary teachers", "Teachers", "% of teachers", 1, "higher",
                                   "Secondary teachers with the minimum required training.", "National standards differ."),
    "vocational_secondary_pupils": ("Pupils in vocational secondary", "Skills & labour", "pupils", 0, "neutral",
                                    "Number of secondary pupils enrolled in vocational programmes.",
                                    "Raw count; not a participation rate or practical-hours measure."),
    "youth_neet": ("Youth not in education, employment or training", "Skills & labour", "% of youth", 1, "lower",
                   "Share of youth not in education, employment or training.", ""),
    "unemployment_basic_education": ("Unemployment · basic education", "Skills & labour", "% of labour force", 1, "lower",
                                     "Unemployment among the labour force with basic education.", ""),
    "unemployment_intermediate_education": ("Unemployment · intermediate education", "Skills & labour", "% of labour force", 1, "lower",
                                            "Unemployment among the labour force with intermediate education.", ""),
    "unemployment_advanced_education": ("Unemployment · advanced education", "Skills & labour", "% of labour force", 1, "lower",
                                        "Unemployment among the labour force with advanced education.", ""),
    "rd_spending_gdp": ("R&D spending (% of GDP)", "Research", "% of GDP", 2, "higher",
                        "Gross domestic expenditure on research and development.",
                        "National R&D, not university-specific research performance."),
    "researchers_per_million": ("Researchers per million people", "Research", "per million people", 0, "higher",
                                "Researchers engaged in R&D per million population.", ""),
    "scientific_articles": ("Scientific and technical articles", "Research", "articles", 0, "neutral",
                            "Scientific and technical journal articles published.", "Raw count; scale-dependent."),
    "patent_resident_applications": ("Resident patent applications", "Research", "applications", 0, "neutral",
                                     "Patent applications filed by residents.", "Raw count; scale-dependent."),
    "patent_nonresident_applications": ("Non-resident patent applications", "Research", "applications", 0, "neutral",
                                        "Patent applications filed by non-residents.", "Raw count; scale-dependent."),
    "gdp_per_capita_ppp": ("GDP per capita (PPP)", "Context", "constant intl. $", 0, "neutral",
                           "Gross domestic product per person at purchasing power parity.", "Check release base year."),
    "population": ("Population", "Context", "people", 0, "neutral", "Total population.", ""),
    "rural_population_pct": ("Rural population", "Context", "% of population", 1, "neutral",
                             "Share of the population living in rural areas.", ""),
    "population_density": ("Population density", "Context", "people per km²", 1, "neutral",
                           "People per square kilometre of land area.", ""),
    "population_growth": ("Population growth", "Context", "annual %", 2, "neutral", "Annual population growth.", ""),
    "inflation_pct": ("Inflation", "Context", "annual %", 1, "neutral", "Consumer price inflation.", ""),
    "internet_users_pct": ("Internet users", "Context", "% of population", 1, "higher",
                           "Individuals using the internet.", ""),
    "electricity_access_pct": ("Access to electricity", "Context", "% of population", 1, "higher",
                               "Population with access to electricity.", ""),
    "poverty_national_line": ("Poverty (national line)", "Context", "% of population", 1, "lower",
                              "Population below the national poverty line.", "National lines are not comparable across countries."),
}

_CHALLENGE = {
    "lays": ("Learning-adjusted years of schooling", "Learning", "years", 2, "higher",
             "Expected years of school adjusted for how much children actually learn (LAYS).",
             "Historical extract; not a measure of a particular school."),
    "secondary_ner_avg": ("Secondary net enrolment (female & male average)", "Access", "%", 1, "higher",
                          "Simple average of female and male secondary net enrolment, same country-year only.",
                          "Average of the two sex-specific rates; not population-weighted."),
    "primary_ner_avg": ("Primary net enrolment (female & male average)", "Access", "%", 1, "higher",
                        "Simple average of female and male primary net enrolment, same country-year only.",
                        "Average of the two sex-specific rates; not population-weighted."),
    "secondary_gender_gap": ("Secondary enrolment gender gap (girls − boys)", "Equity", "percentage points", 1, "diverging",
                             "Female minus male secondary net enrolment in the same year. Negative = girls behind.",
                             "Signed gap; both directions can signal inequity."),
    "primary_gender_gap": ("Primary enrolment gender gap (girls − boys)", "Equity", "percentage points", 1, "diverging",
                           "Female minus male primary net enrolment in the same year. Negative = girls behind.",
                           "Signed gap; both directions can signal inequity."),
    "tertiary_gender_gap": ("Tertiary enrolment gender gap (women − men)", "Equity", "percentage points", 1, "diverging",
                            "Female minus male tertiary gross enrolment in the same year.",
                            "Gross ratios; signed gap."),
    "out_of_school_total": ("Out-of-school children and youth", "Access", "persons", 0, "lower",
                            "Out-of-school children, adolescents and youth of primary and secondary age (female + male).",
                            "Raw count, not a rate — larger countries have larger counts."),
    "no_formal_edu_pct": ("Population with no formal education", "Access", "% of population", 1, "lower",
                          "Share of the population with no formal education (long-run historical series).",
                          "Five- to ten-year observation spacing; old observations are not current."),
}

_HCI = {
    "hcip_mf": ("Human Capital Index+ (HCI+)", "Human capital", "index", 1, "higher",
                "World Bank HCI+ composite of health, schooling and work components.",
                "Composite index; component definitions follow the HCI+ release."),
    "eys_mf": ("Expected years of school", "Human capital", "years", 2, "higher",
               "Years of school a child can expect to complete by age 18.", "Quantity only — not learning."),
    "hlo_mf": ("Harmonized learning outcomes", "Human capital", "test-score points", 0, "higher",
               "Harmonized test scores across international assessments (300 = minimum, 625 = advanced).",
               "Assessment coverage and years vary by country."),
    "lays_mf": ("HCI+ learning-adjusted years of school", "Human capital", "years", 2, "higher",
                "Expected years of school multiplied by harmonized learning relative to a benchmark.",
                "HCI+ vintage; do not mix with the challenge LAYS extract in one comparison."),
}

MALE_SEC = "Combined total net enrolment rate, secondary, male"
FEMALE_SEC = "Combined total net enrolment rate, secondary, female"
MALE_PRI = "Combined total net enrolment rate, primary, male"
FEMALE_PRI = "Combined total net enrolment rate, primary, female"
MALE_TER = "Combined gross enrolment ratio for tertiary education, male"
FEMALE_TER = "Combined gross enrolment ratio for tertiary education, female"
OOS_M = "Out-of-school children, adolescents and youth of primary and secondary school age, male (number)"
OOS_F = "Out-of-school children, adolescents and youth of primary and secondary school age, female (number)"


@lru_cache(maxsize=1)
def countries() -> pd.DataFrame:
    meta = country_metadata().copy()
    meta["region"] = meta["region"].astype(str).str.strip()
    meta["income_group"] = meta["income_group"].astype(str).str.strip()
    return meta[["country_code", "country", "region", "income_group"]].reset_index(drop=True)


def _block(frame, code_col, year_col, values, indicator):
    out = pd.DataFrame({"country_code": frame[code_col].values, "year": frame[year_col].values,
                        "value": pd.to_numeric(values, errors="coerce").values})
    out["indicator_id"] = indicator
    return out


@lru_cache(maxsize=1)
def observations() -> pd.DataFrame:
    """Long table: indicator_id, country_code, year, value (nonmissing, countries only)."""
    blocks = []
    codes = set(countries().country_code)
    wdi = pd.read_csv(EXTERNAL / "wdi" / "world_bank_indicators_long.csv",
                      usecols=["country_code", "year", "feature", "value"], encoding="utf-8-sig")
    wdi = wdi.rename(columns={"feature": "indicator_id"})
    blocks.append(wdi[["indicator_id", "country_code", "year", "value"]])

    frames = challenge_frames()
    lays = frames["learning_adjusted_years.csv"]
    blocks.append(_block(lays, "Code", "Year", lays["Learning-Adjusted Years of School"], "lays"))
    gender = frames["gender_edu_gap.csv"]
    gender = gender[gender.Year.ge(1970)]
    for male, female, avg_id, gap_id in ((MALE_SEC, FEMALE_SEC, "secondary_ner_avg", "secondary_gender_gap"),
                                         (MALE_PRI, FEMALE_PRI, "primary_ner_avg", "primary_gender_gap"),
                                         (MALE_TER, FEMALE_TER, None, "tertiary_gender_gap")):
        paired = gender[gender[male].notna() & gender[female].notna()]
        if avg_id:
            blocks.append(_block(paired, "Code", "Year", (paired[male] + paired[female]) / 2, avg_id))
        blocks.append(_block(paired, "Code", "Year", paired[female] - paired[male], gap_id))
    oos = frames["out_of_school_children.csv"]
    paired = oos[oos[OOS_M].notna() & oos[OOS_F].notna()]
    blocks.append(_block(paired, "Code", "Year", paired[OOS_M] + paired[OOS_F], "out_of_school_total"))
    basic = frames["basic_edu_share.csv"]
    basic = basic[basic.Year.ge(1950)]
    blocks.append(_block(basic, "Code", "Year",
                         basic["Share of population with no formal education, 1820-2020"], "no_formal_edu_pct"))

    hci = pd.read_csv(EXTERNAL / "official_files" / "hci_plus_index_panel.csv", na_values=["NA"])
    for column in _HCI:
        blocks.append(_block(hci, "iso3c", "year", hci[column], column))

    data = pd.concat(blocks, ignore_index=True)
    data = data[data.country_code.isin(codes) & data.value.notna()]
    data["year"] = data.year.astype(int)
    data = data.drop_duplicates(["indicator_id", "country_code", "year"], keep="first")
    return data.reset_index(drop=True)


def _source(indicator_id):
    if indicator_id in _WDI:
        return "World Bank WDI (downloaded API extract)"
    if indicator_id in _HCI:
        return "World Bank Human Capital Index+ panel"
    return CHALLENGE


@lru_cache(maxsize=1)
def wdi_codes() -> dict:
    frame = pd.read_csv(EXTERNAL / "wdi" / "world_bank_indicators_long.csv",
                        usecols=["feature", "indicator_code"], encoding="utf-8-sig").drop_duplicates()
    return dict(zip(frame.feature, frame.indicator_code))


@lru_cache(maxsize=1)
def catalog() -> list:
    """Indicator catalogue built from observations actually present."""
    data = observations()
    stats = data.groupby("indicator_id").agg(
        countries=("country_code", "nunique"), observations=("value", "size"),
        first_year=("year", "min"), last_year=("year", "max"))
    rows = []
    codes = wdi_codes()
    for table in (_CHALLENGE, _HCI, _WDI):
        for indicator, (label, category, unit, decimals, direction, description, guardrail) in table.items():
            if indicator not in stats.index:
                continue
            stat = stats.loc[indicator]
            url = (WDI_URL.format(code=codes[indicator]) if indicator in codes
                   else HCI_URL if indicator in _HCI else "data/raw (supplied challenge files)")
            rows.append({
                "id": indicator, "label": label, "category": category, "unit": unit,
                "decimals": decimals, "direction": direction, "description": description,
                "guardrail": guardrail, "source": _source(indicator), "source_url": url,
                "countries": int(stat.countries), "observations": int(stat.observations),
                "first_year": int(stat.first_year), "last_year": int(stat.last_year),
            })
    order = {name: index for index, name in enumerate(CATEGORIES)}
    return sorted(rows, key=lambda row: (order[row["category"]], row["label"]))


def indicator(indicator_id) -> dict:
    for row in catalog():
        if row["id"] == indicator_id:
            return row
    raise KeyError(indicator_id)


def years_for(indicator_id) -> list:
    """Years with at least one country observation, with per-year coverage."""
    data = observations()
    counts = data[data.indicator_id.eq(indicator_id)].groupby("year").country_code.nunique()
    return [(int(year), int(count)) for year, count in counts.sort_index().items()]


def default_year(indicator_id) -> int:
    """Most recent year whose coverage is at least half the best year's coverage."""
    years = years_for(indicator_id)
    best = max(count for _, count in years)
    eligible = [year for year, count in years if count >= 0.5 * best]
    return max(eligible)


def map_rows(indicator_id, year, mode="same", region=None, income=None) -> pd.DataFrame:
    """All countries (filtered), value or NaN, with the year actually observed.

    ``mode='same'``: only observations from exactly ``year``.
    ``mode='latest'``: the most recent observation at or before ``year``.
    """
    meta = countries()
    if region:
        meta = meta[meta.region.isin(region)]
    if income:
        meta = meta[meta.income_group.isin(income)]
    data = observations()
    data = data[data.indicator_id.eq(indicator_id)]
    if mode == "same":
        data = data[data.year.eq(year)]
    else:
        data = data[data.year.le(year)].sort_values("year").drop_duplicates("country_code", keep="last")
    merged = meta.merge(data[["country_code", "year", "value"]], on="country_code", how="left")
    merged["status"] = merged.value.notna().map({True: "Observed", False: "No observation"})
    return merged


def country_series(code, indicator_id) -> pd.DataFrame:
    data = observations()
    rows = data[data.indicator_id.eq(indicator_id) & data.country_code.eq(code)]
    return rows.sort_values("year")[["year", "value"]].reset_index(drop=True)


def latest_values(code, max_year=None) -> dict:
    data = observations()
    rows = data[data.country_code.eq(code)]
    if max_year is not None:
        rows = rows[rows.year.le(max_year)]
    rows = rows.sort_values("year").drop_duplicates("indicator_id", keep="last")
    return {row.indicator_id: (float(row.value), int(row.year)) for row in rows.itertuples()}


def peer_median(indicator_id, year, code, group="region", minimum=5):
    """Median of the country's region (or income group) in the same year, if enough peers."""
    meta = countries().set_index("country_code")
    if code not in meta.index:
        return None
    label = meta.loc[code, group]
    peers = set(meta.index[meta[group].eq(label)])
    data = observations()
    rows = data[data.indicator_id.eq(indicator_id) & data.year.eq(year) & data.country_code.isin(peers)]
    if len(rows) < minimum:
        return None
    return {"group": label, "median": float(rows.value.median()), "n": int(len(rows))}


def coverage_summary() -> dict:
    data = observations()
    return {
        "countries": int(data.country_code.nunique()),
        "indicators": len(catalog()),
        "observations": int(len(data)),
        "first_year": int(data.year.min()),
        "last_year": int(data.year.max()),
        "eligible_geographies": int(len(countries())),
    }


def coverage_heatmap(category=None, start=2000) -> pd.DataFrame:
    data = observations()
    ids = [row["id"] for row in catalog() if category in (None, row["category"])]
    data = data[data.indicator_id.isin(ids) & data.year.ge(start)]
    table = data.groupby(["indicator_id", "year"]).country_code.nunique().unstack(fill_value=0)
    labels = {row["id"]: row["label"] for row in catalog()}
    table.index = [labels[i] for i in table.index]
    return table


def world_out_of_school(year=2019):
    """Historical World aggregate from the supplied extract, if present."""
    frame = challenge_frames()["out_of_school_children.csv"]
    rows = frame[frame.Entity.eq("World") & frame.Year.eq(year)]
    if rows.empty or rows[[OOS_M, OOS_F]].isna().any(axis=None):
        return None
    row = rows.iloc[0]
    return float(row[OOS_M] + row[OOS_F])
