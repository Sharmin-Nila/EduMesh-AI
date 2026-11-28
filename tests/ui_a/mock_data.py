"""Fixed MOCK results for the UI A screens.

Every number is written out here; nothing is calculated while the app runs.
- SOURCE_EXTRACT: copied from the challenge CSVs in data/raw (totals are the
  male and female counts added once, when this file was written).
- REPORTED: quoted from the V4 build guide and not reproduced here.
- SIMULATED: invented examples, not observations of any real institution.
"""

CRORE = 10_000_000

RAW_OOS = "data/raw/out_of_school_children.csv"
RAW_LAYS = "data/raw/learning_adjusted_years.csv"
RAW_ACCESS = "data/raw/basic_edu_share.csv"
RAW_GENDER = "data/raw/gender_edu_gap.csv"
GUIDE = "V4 build guide"


def _metric(metric_id, name, value, unit, formula, inputs, *, group="", threshold=None,
            data_status="SIMULATED", limitations="Simulated example.", **extra):
    return {
        "metric_id": metric_id, "name": name, "value": value, "unit": unit,
        "formula": formula, "inputs": inputs, "threshold": threshold,
        "data_status": data_status, "limitations": limitations, "group": group, **extra,
    }


# --- A5 efficiency ----------------------------------------------------------

def _efficiency(snapshot_id, safe_seats, coverage, gap):
    m = _metric
    metrics = [
        m("IAI", "Infrastructure adequacy index", 64, "index",
          "Sum of weight × normalised component",
          {"safe_seats": 70, "basic_facilities": 80, "access": 60,
           "learning_facilities": 40, "inclusion": 50}, group="infrastructure",
          limitations="Safety and statutory needs override the index."),
        m("SSC", "Safe seat coverage", coverage, "percent",
          "100 × safe effective seats / verified demand",
          {"safe_seats": safe_seats, "verified_demand": 1000}, group="infrastructure",
          threshold="Investigate below 100%",
          limitations="Confirm shifts and catchment before choosing an option."),
        m("SG", "Safe seat gap", gap, "seats", "max(0, demand − safe effective seats)",
          {"verified_demand": 1000, "safe_seats": safe_seats}, group="infrastructure",
          limitations="A gap is not a construction cost."),
        m("FLS", "Functional lab share", 60, "percent", "100 × functional labs / total labs",
          {"functional_labs": 3, "total_labs": 5}, group="infrastructure",
          limitations="No labs is a facility gap, not zero use."),
        m("IUR", "Infrastructure utilization rate", 25, "percent",
          "100 × used hours / available safe functional hours",
          {"used_hours": 50, "available_hours": 200}, group="capacity",
          threshold="Low below 50% (illustrative, editable)",
          limitations="Low use is a signal to investigate. It does not show lost money."),
        m("LCE", "Learning conversion efficiency", 50, "percent", "100 × LAYS / EYS",
          {"lays": 6, "expected_years": 12}, group="learning",
          limitations="Same release, population and year only. Not fiscal efficiency."),
        m("LG", "Learning adjustment gap", 6, "years", "EYS − LAYS",
          {"expected_years": 12, "lays": 6}, group="learning",
          limitations="Not observed dropout."),
        m("PLR", "Practical learning ratio", 20, "percent",
          "100 × delivered practical hours / all delivered instruction hours",
          {"practical_hours": 8, "instruction_hours": 40}, group="practical",
          limitations="Compare by subject and level."),
        m("PCDR", "Practical class delivery rate", 40, "percent",
          "100 × delivered practical hours / scheduled practical hours",
          {"delivered_hours": 8, "scheduled_hours": 20}, group="practical",
          threshold="Target 80% (illustrative)",
          limitations="Check staffing, materials and lab readiness."),
        m("PCS", "Practical competency rate", None, "percent",
          "100 × learners meeting the standard / assessed learners",
          {"learners_meeting_standard": None, "assessed_learners": None},
          group="practical", data_status="MISSING",
          limitations="No comparable practical assessment is available."),
        m("PTR", "Pupil-teacher ratio", 25, "per_teacher",
          "enrolled students / teacher FTE", {"students": 500, "teacher_fte": 20},
          group="workforce", limitations="Subject teacher gaps still matter."),
        m("TTR", "Trained teacher share", 75, "percent",
          "100 × trained eligible teachers / eligible teachers",
          {"trained": 15, "eligible": 20}, group="workforce",
          limitations="Training does not guarantee teaching quality."),
        m("RETENTION", "Cohort retention", 68, "percent",
          "Retained cohort / eligible cohort (value supplied by the service)",
          {"target": "90% (illustrative)"}, group="workforce",
          limitations="Local cohort record, separate from national enrolment."),
        m("LCL", "Learning conversion loss", 50, "percent", "100 × (1 − LAYS / EYS)",
          {"lays": 6, "expected_years": 12}, group="loss",
          limitations="A quality adjustment. Never multiply it by a budget."),
        m("AUR", "Asset underutilization ratio", 75, "percent",
          "100 × (1 − used hours / available functional hours)",
          {"used_hours": 50, "available_hours": 200}, group="loss",
          limitations="Idle capacity, not money lost."),
        m("AER", "Avoidable expenditure ratio", 50, "percent",
          "100 × (equal-service baseline cost − alternative cost) / baseline cost",
          {"baseline_bdt": 400000, "alternative_bdt": 200000, "equal_service": "yes"},
          group="loss", limitations="Modelled cost avoidance, not a realised saving."),
    ]
    return {
        "status": "OK", "data_mode": "MOCK", "data_status": "SIMULATED",
        "source_refs": ["DEMO-FACILITY-01"], "observation_period": "2026-27",
        "snapshot_id": snapshot_id,
        "warnings": ["Simulated, separate examples. They do not describe one institution."],
        "metrics": metrics,
        "charts": {
            "iai_components": [
                {"name": name, "score": score, "weight": weight, "scope": "Example index"}
                for name, score, weight in (
                    ("Safe seats", 70, .30), ("Basic facilities", 80, .25), ("Access", 60, .20),
                    ("Learning facilities", 40, .15), ("Inclusion", 50, .10))
            ],
            "seats": {"demand": 1000, "safe_seats": safe_seats, "scope": "DEMO-P01"},
            "capacity_use": {"used_pct": 25, "unused_pct": 75, "scope": "DEMO-LAB-01"},
            "learning_years": {"expected": 12, "adjusted": 6, "scope": "Example cohort"},
            "practical_hours": {"scheduled": 20, "delivered": 8, "scope": "Example subject"},
        },
    }


DIAGNOSE = {
    "DEMO-SNAPSHOT": _efficiency("DEMO-SNAPSHOT", 700, 70, 300),
    "DEMO-SNAPSHOT-B": _efficiency("DEMO-SNAPSHOT-B", 1050, 105, 0),
}


# --- A1 global overview -----------------------------------------------------

OVERVIEW = {
    "status": "OK", "data_mode": "MOCK", "data_status": "SOURCE_EXTRACT",
    "source_refs": [RAW_OOS, RAW_LAYS, RAW_ACCESS],
    "observation_period": "see each item",
    "warnings": ["Historical values copied from the challenge files. They do not describe today."],
    "metrics": [
        _metric("OOS", "World out-of-school total", 257_042_220, "persons",
                "male count + female count",
                {"male": 129_325_630, "female": 127_716_590}, data_status="SOURCE_EXTRACT",
                limitations="A count shows scale, not severity.",
                observation_period="2019", source_refs=[RAW_OOS]),
        _metric("OOSR", "World out-of-school rate", None, "percent",
                "100 × out-of-school count / matching school-age population",
                {"out_of_school": 257_042_220, "school_age_population": None},
                data_status="MISSING",
                limitations="No matching school-age population, so only the count is shown.",
                observation_period="2019", source_refs=[RAW_OOS]),
        _metric("ACCESS", "World: no formal education", 13, "percent",
                "Reported share", {"entity": "World"}, data_status="SOURCE_EXTRACT",
                limitations="Historical attainment, not current access for children.",
                observation_period="2020", source_refs=[RAW_ACCESS]),
        _metric("LAYS", "Bangladesh learning-adjusted years", 5.99, "years", "Reported value",
                {"entity": "Bangladesh"}, data_status="SOURCE_EXTRACT",
                limitations="Not a test score.", observation_period="2020",
                source_refs=[RAW_LAYS]),
        _metric("LAYS", "Niger learning-adjusted years", 2.68, "years", "Reported value",
                {"entity": "Niger"}, data_status="SOURCE_EXTRACT",
                limitations="Not a test score.", observation_period="2020",
                source_refs=[RAW_LAYS]),
    ],
    "oos_sources": [RAW_OOS],
    "oos_trend": [
        {"year": year, "total": total} for year, total in (
            (1998, 381676540), (1999, 379578030), (2000, 375363060), (2001, 372936240),
            (2002, 366509040), (2003, 349120560), (2004, 339223360), (2005, 330292320),
            (2006, 322766260), (2007, 303505010), (2008, 292464900), (2009, 287420040),
            (2010, 278468180), (2011, 273188880), (2012, 268210374), (2013, 263589350),
            (2014, 263920570), (2015, 260498590), (2016, 257586730), (2017, 255649380),
            (2018, 256719700), (2019, 257042220))
    ],
    "regions_period": "2019",
    "regions": [
        {"region": region, "total": total} for region, total in (
            ("Sub-Saharan Africa", 102402720), ("South Asia", 93454508),
            ("East Asia and the Pacific", 32800821), ("Middle East and North Africa", 11942743),
            ("Latin America and Caribbean", 10433086), ("Europe and Central Asia", 5202208),
            ("North America", 806141))
    ],
    "lays_sources": [RAW_LAYS],
    "countries_period": "2020",
    "countries": [
        {"code": code, "name": name, "lays": lays, "year": 2020} for code, name, lays in (
            ("BGD", "Bangladesh", 5.99), ("BFA", "Burkina Faso", 4.53), ("TCD", "Chad", 2.83),
            ("FIN", "Finland", 11.74), ("DEU", "Germany", 11.03), ("IND", "India", 7.10),
            ("IDN", "Indonesia", 7.83), ("MYS", "Malaysia", 8.89), ("MLI", "Mali", 2.58),
            ("MOZ", "Mozambique", 4.47), ("NPL", "Nepal", 7.23), ("NER", "Niger", 2.68),
            ("PAK", "Pakistan", 5.08), ("PHL", "Philippines", 7.49), ("SGP", "Singapore", 12.81),
            ("KOR", "South Korea", 11.68), ("LKA", "Sri Lanka", 8.46), ("VNM", "Vietnam", 10.68))
    ],
    "coverage": [
        {"Dataset": name, "Rows": rows, "Years": years, "Note": note}
        for name, rows, years, note in (
            ("basic_edu_share.csv", 468, "1820–2020", "Historical attainment"),
            ("gender_edu_gap.csv", 9228, "1820–2021", "Many missing enrolment values"),
            ("learning_adjusted_years.csv", 637, "2010–2020", "2010, 2017, 2018 and 2020"),
            ("out_of_school_children.csv", 2580, "1970–2019", "Includes regional totals"))
    ],
}


# --- A2 country diagnosis ---------------------------------------------------

_BENCHMARK = {
    "cohort": {"observations": 135, "r_squared": 0.819, "profiles": 117,
               "complete": 88, "transition_unknown": 29},
    # Endpoints of the reported line LAYS = 1.22 + 0.094 × mean secondary enrolment.
    "line": [[0, 1.22], [100, 10.62]],
    "period": "LAYS 2017–2020; enrolment 2013 onward",
    "data_status": "REPORTED",
    "source_refs": [GUIDE, RAW_LAYS, RAW_GENDER],
}


def _profile(code, name, *, lays, no_formal, secondary, secondary_year, mean_secondary,
             expected, residual, primary, primary_year, transition, gender_gap, flags):
    def source_metric(metric_id, label, value, unit, formula, inputs, year, status, note):
        return _metric(metric_id, label, value, unit, formula, inputs, data_status=status,
                       limitations=note, observation_period=str(year or "UNKNOWN"))

    return {
        "status": "OK", "data_mode": "MOCK", "data_status": "SOURCE_EXTRACT",
        "source_refs": [RAW_GENDER, RAW_LAYS, RAW_ACCESS, GUIDE],
        "observation_period": "see each item", "warnings": [],
        "code": code, "name": name,
        "metrics": [
            source_metric("LAYS", "Learning-adjusted years", lays, "years", "Reported value",
                          {"entity": name}, 2020, "SOURCE_EXTRACT", "Not a test score."),
            source_metric("LCG", "Learning-conversion gap", residual, "years",
                          "actual LAYS − regression-expected LAYS",
                          {"actual": lays, "expected": expected},
                          f"LAYS 2020, enrolment {secondary_year}", "REPORTED",
                          "Relative benchmark, not money lost or cause."),
            source_metric("TG", "Primary to secondary enrolment gap", transition, "points",
                          "primary mean − secondary mean, same year",
                          {"primary_male": primary[1], "primary_female": primary[0],
                           "secondary_male": secondary[1], "secondary_female": secondary[0]},
                          primary_year,
                          "MISSING" if transition is None else "REPORTED",
                          "Cross-sectional gap, not cohort dropout."),
            source_metric("GG", "Secondary gender gap", gender_gap, "points",
                          "female enrolment − male enrolment",
                          {"female": secondary[0], "male": secondary[1]}, secondary_year,
                          "REPORTED", "Positive means boys are behind."),
        ],
        "benchmark": _BENCHMARK,
        "benchmark_point": {"ner": mean_secondary, "lays": lays, "expected": expected,
                            "residual": residual},
        "gender_gap": {"value": gender_gap, "year": secondary_year},
        "enrolment": [
            {"level": "Primary", "female": primary[0], "male": primary[1], "year": primary_year},
            {"level": "Secondary", "female": secondary[0], "male": secondary[1],
             "year": secondary_year},
        ],
        "flags": [
            {"name": flag_name, "state": state, "value": value, "unit": unit, "year": year,
             "threshold": threshold, "note": note}
            for flag_name, state, value, unit, year, threshold, note in (
                ("Access", flags[0], no_formal, "percent", 2020,
                 "No formal education ≥ 25%", "Historical attainment only."),
                ("Transition", flags[1], transition, "points", primary_year,
                 "Gap ≥ 30 points, same year",
                 "No same-year primary data from 2013." if transition is None
                 else "Not cohort dropout."),
                ("Learning", flags[2], residual, "years", 2020, "Gap ≤ −1 year",
                 "Relative benchmark."),
                ("Equity", flags[3], gender_gap, "points", secondary_year,
                 "Absolute gap ≥ 5 points", "Check barriers for the group behind."))
        ],
    }


PROFILES = {
    "BGD": _profile(
        "BGD", "Bangladesh", lays=5.99, no_formal=25, secondary=(72.3, 61.1),
        secondary_year=2018, mean_secondary=66.7, expected=7.48, residual=-1.49,
        primary=(None, None), primary_year=None, transition=None, gender_gap=11.2,
        flags=("FLAGGED", "UNKNOWN", "FLAGGED", "FLAGGED")),
    "NER": _profile(
        "NER", "Niger", lays=2.68, no_formal=67, secondary=(17.1, 23.0),
        secondary_year=2017, mean_secondary=20.0, expected=3.10, residual=-0.41,
        primary=(60.2, 69.9), primary_year=2017, transition=45.03, gender_gap=-5.9,
        flags=("FLAGGED", "FLAGGED", "NOT_FLAGGED", "FLAGGED")),
}


# --- A7 model results -------------------------------------------------------

MODELS = {
    "status": "OK", "data_mode": "MOCK", "data_status": "REPORTED",
    "source_refs": [GUIDE], "observation_period": "historical", "warnings": [],
    "forecast": {
        "status": "REPORTED", "data_status": "REPORTED", "source_refs": [GUIDE],
        "note": "Earlier reported results. Not yet reproduced by this project.",
        "scope": "Mean secondary net enrolment, one year ahead",
        "period": "Test years 2015–2019", "test_rows": 264, "test_countries": 96,
        "errors": [
            {"model": "Ridge", "mae_pp": 1.174},
            {"model": "No change", "mae_pp": 1.281},
            {"model": "Trend continuation", "mae_pp": 1.379},
        ],
    },
    "robustness": {
        "status": "REPORTED", "data_status": "REPORTED", "source_refs": [GUIDE],
        "note": "Earlier reported results. Not yet reproduced by this project.",
        "period": "LAYS 2017–2020",
        "variants": [
            {"Rule": "Latest enrolment from 2013", "Countries": 135, "R²": 0.819,
             "Bangladesh gap (years)": -1.49},
            {"Rule": "Years at most 2 apart", "Countries": 55, "R²": 0.768,
             "Bangladesh gap (years)": -1.14},
        ],
    },
    "panel": {"status": "UNAVAILABLE", "reason":
              "Comparable spending and outcome panel data have not been validated."},
    "peer_efficiency": {"status": "UNAVAILABLE", "reason":
                        "Peer efficiency (DEA) needs enough comparable institutions with "
                        "verified inputs and outputs."},
}


# --- A7 metric library ------------------------------------------------------

_LIBRARY = """
IAI|Infrastructure adequacy index|Sum of weight × normalised component|index|A5|Safety and statutory needs override it.
SSC|Safe seat coverage|100 × safe effective seats / verified demand|percent|A5|Confirm shifts and catchment.
SG|Safe seat gap|max(0, demand − safe effective seats)|seats|A5|Needs local verification.
IUR|Infrastructure utilization rate|100 × used hours / available safe functional hours|percent|A5|Investigate the reasons for low use.
AUR|Asset underutilization ratio|100 × (1 − used hours / available hours)|percent|A5|Idle capacity, not money lost.
FLS|Functional lab share|100 × functional labs / total labs|percent|A5|No labs is a facility gap.
LCG|Learning-conversion gap|actual LAYS − regression-expected LAYS|years|A2|Relative benchmark, not cause.
LCE|Learning conversion efficiency|100 × LAYS / EYS|percent|A5|Same release; not fiscal efficiency.
LG|Learning adjustment gap|EYS − LAYS|years|A5|Not observed dropout.
LCL|Learning conversion loss|100 × (1 − LAYS / EYS)|percent|A5|Quality adjustment only.
PLR|Practical learning ratio|100 × practical hours / delivered instruction hours|percent|A5|Compare by subject and level.
PCDR|Practical class delivery rate|100 × delivered / scheduled practical hours|percent|A5|Confirm the actual schedule.
PCS|Practical competency rate|100 × learners meeting standard / assessed|percent|A5|Report participation and assessment version.
PTR|Pupil-teacher ratio|students / teacher FTE|pupils per teacher|A5|Does not prove adequate staffing.
TTR|Trained teacher share|100 × trained / eligible teachers|percent|A5|Not teaching quality.
TG|Primary to secondary enrolment gap|primary mean − secondary mean, same year|points|A2|Not cohort dropout.
GG|Secondary gender gap|female − male enrolment, same year|points|A2|Look in both directions.
OOSR|Out-of-school rate|100 × out-of-school count / matching population|percent|A1|Age, level and year must match.
BER|Budget execution ratio|100 × actual / approved|percent|A4|Revised denominator is a separate measure.
BSC|Budget spending composition|100 × category actual / total actual|percent|A4|Development is not construction.
BCV|Budget classification coverage|100 × classified / audited actual|percent|A4|Show the unclassified part.
RSP|Real spending per learner|inflation-adjusted spending / matched learners|BDT|A4|Same level, period and price base.
RIR|Research investment ratio|100 × actual research spending / total actual spending|percent|A6|National R&D is separate.
RER|Research execution ratio|100 × actual research / approved research budget|percent|A6|Check what blocks execution.
RIE|Research investment efficiency|outputs / lagged real research spending|per crore|A6|Not causal or a universal ranking.
UICR|University-industry collaboration ratio|100 × verified joint projects / research projects|percent|A6|Signed agreements alone do not count.
IFS|Industry research funding share|100 × industry funds / total research funds|percent|A6|Do not double count matching funds.
ILR|Industry leverage ratio|external contribution / public contribution|times|A6|Separate committed from received.
GEP|Graduate employment and tracer coverage|100 × employed / traced; 100 × traced / eligible|percent|A6|Always show the response rate.
CRUR|Circular resource utilization rate|100 × reused or repaired units / units delivered|percent|Planning (Member 3)|Equal and compatible service.
DC|Demand coverage|100 × delivered units / verified demand|percent|Planning (Member 3)|Keep unmet demand visible.
AER|Avoidable expenditure ratio|100 × (baseline − alternative) / baseline cost|percent|A5 and planning|Only for equal service.
SPS|Sustainable procurement share|100 × sustainable purchases / procurement value|percent|Planning (Member 3)|Needs approved local criteria.
SCC|Sustainability curriculum coverage|100 × learners reached / eligible learners|percent|Planning (Member 3)|Reach is not learning.
EUI|Resource intensity per service|annual kWh, m³ or kg / service units|per unit|Planning (Member 3)|Same scope and conditions.
"""

LIBRARY = {
    "status": "OK", "data_mode": "MOCK", "data_status": "REPORTED",
    "source_refs": [f"{GUIDE} §8.8"], "observation_period": "definitions", "warnings": [],
    "metrics": [
        dict(zip(("metric_id", "name", "formula", "unit", "screen", "limitations"),
                 line.split("|"), strict=True))
        for line in _LIBRARY.strip().splitlines()
    ],
}


# --- A4 budget history ------------------------------------------------------

def _budget():
    m = _metric
    categories = (
        ("New construction", 11_200_000), ("Maintenance and safety", 5_600_000),
        ("Salaries and benefits", 35_600_000), ("Administration", 3_600_000),
        ("Teacher support", 2_400_000), ("Practical delivery", 3_200_000),
        ("Lab operations and equipment", 2_400_000), ("Learning materials", 3_200_000),
        ("Student support", 2_000_000), ("Research", 1_600_000),
        ("Industry collaboration", 800_000), ("Circular procurement", 400_000),
        ("Unclassified", 8_000_000),
    )
    return {
        "status": "OK", "data_mode": "MOCK", "data_status": "SIMULATED",
        "source_refs": ["DEMO-BUDGET-01"], "observation_period": "2022-23 to 2025-26",
        "scope": "Simulated authority, all levels",
        "warnings": ["Simulated budget history. Not a Bangladesh government budget.",
                     "2025-26 has no revised or actual figures yet."],
        "metrics": [
            m("BER", "Execution against approved", 80, "percent", "100 × actual / approved",
              {"actual_bdt": 8 * CRORE, "approved_bdt": 10 * CRORE},
              limitations="Underspending has several possible causes.",
              observation_period="2024-25"),
            m("BER", "Execution against revised", 88.89, "percent", "100 × actual / revised",
              {"actual_bdt": 8 * CRORE, "revised_bdt": 9 * CRORE},
              limitations="A different measure from execution against approved.",
              observation_period="2024-25"),
            m("BCV", "Classification coverage", 90, "percent",
              "100 × classified / audited actual",
              {"classified_bdt": 72_000_000, "actual_bdt": 8 * CRORE},
              limitations="10% of spending is unclassified.", observation_period="2024-25"),
            m("BSC", "New construction share", 14, "percent",
              "100 × construction actual / total actual",
              {"construction_bdt": 11_200_000, "actual_bdt": 8 * CRORE},
              limitations="A share is not proof of overinvestment.",
              observation_period="2024-25"),
            m("RSP", "Real spending per learner", 40_000, "BDT",
              "inflation-adjusted spending / matched learners",
              {"learners": 2000, "price_base": "2022-23"},
              limitations="Compare the same level and price base only.",
              observation_period="2024-25"),
        ],
        "years": [
            {"fiscal_year": year, "approved": approved, "revised": revised, "actual": actual}
            for year, approved, revised, actual in (
                ("2022-23", 8 * CRORE, 75_000_000, 7 * CRORE),
                ("2023-24", 9 * CRORE, 85_000_000, 75_000_000),
                ("2024-25", 10 * CRORE, 9 * CRORE, 8 * CRORE),
                ("2025-26", 11 * CRORE, None, None))
        ],
        "categories_period": "2024-25",
        "categories": [{"fiscal_year": "2024-25", "category": name, "actual": amount}
                       for name, amount in categories],
        "price_base": "constant 2022-23 prices",
        "real_spend": [
            {"fiscal_year": year, "per_learner_bdt": value} for year, value in (
                ("2022-23", 37_000), ("2023-24", 38_500), ("2024-25", 40_000), ("2025-26", None))
        ],
    }


BUDGET = {"all": _budget()}


# --- A6 research and skills -------------------------------------------------

def _research(snapshot_id):
    m = _metric

    def chart(group, title, unit, *items):
        return {"group": group, "title": title, "unit": unit,
                "items": [{"label": label, "value": value} for label, value in items]}

    return {
        "status": "OK", "data_mode": "MOCK", "data_status": "SIMULATED",
        "source_refs": ["DEMO-RESEARCH-01"], "observation_period": "2026-27",
        "snapshot_id": snapshot_id, "scope": "DEMO-U01 example",
        "warnings": ["Simulated, separate examples. Amounts differ between them."],
        "metrics": [
            m("RIR", "Research investment ratio", 5, "percent",
              "100 × actual research spending / total actual spending",
              {"research_bdt": 2 * CRORE, "total_bdt": 40 * CRORE}, group="funding",
              threshold="Target 8% (fictional officer setting)"),
            m("RER", "Research execution ratio", 66.67, "percent",
              "100 × actual / approved research budget",
              {"actual_bdt": 2 * CRORE, "approved_bdt": 3 * CRORE}, group="funding",
              limitations="Check procurement and readiness before raising funds."),
            m("RIE", "Papers per real crore", 3, "per_crore",
              "eligible papers / lagged real research spending",
              {"papers": 12, "real_spending_crore": 4}, group="outputs",
              limitations="Compare within field and output window."),
            m("RIE", "Prototypes per real crore", 0.5, "per_crore",
              "validated prototypes / lagged real research spending",
              {"prototypes": 2, "real_spending_crore": 4}, group="outputs",
              limitations="Not comparable with paper counts."),
            m("UICR", "Industry collaboration ratio", 20, "percent",
              "100 × verified joint projects / research projects",
              {"joint": 4, "all_projects": 20}, group="industry",
              limitations="Count active work, not signed agreements."),
            m("IFS", "Industry funding share", 25, "percent",
              "100 × industry research funds / total research funds",
              {"industry_bdt": 5_000_000, "total_bdt": 2 * CRORE}, group="industry"),
            m("ILR", "Industry leverage ratio", 0.5, "times",
              "external contribution / public contribution",
              {"external_bdt": 5_000_000, "public_bdt": CRORE}, group="industry",
              limitations="Separate committed from received money."),
            m("GEP", "Employed among traced graduates", 75, "percent", "100 × employed / traced",
              {"employed": 60, "traced": 80}, group="employment",
              limitations="Not all graduates. Job demand also matters."),
            m("GEP", "Tracer response rate", 80, "percent", "100 × traced / eligible",
              {"traced": 80, "eligible": 100}, group="employment"),
        ],
        "charts": [
            chart("funding", "Research budget", "BDT",
                  ("Approved", 3 * CRORE), ("Actual", 2 * CRORE)),
            chart("outputs", "Papers", "Papers per real crore", ("Papers", 3)),
            chart("outputs", "Prototypes", "Prototypes per real crore", ("Prototypes", 0.5)),
            chart("industry", "Research projects", "Projects",
                  ("All", 20), ("Joint with industry", 4)),
            chart("industry", "Co-funding example", "BDT",
                  ("Public", CRORE), ("External", 5_000_000)),
            chart("employment", "Tracer cohort", "Graduates",
                  ("Eligible", 100), ("Traced", 80), ("Employed", 60)),
        ],
    }


RESEARCH = {sid: _research(sid) for sid in ("DEMO-SNAPSHOT", "DEMO-SNAPSHOT-B")}
