"""Historical education screening; national signals never establish local need."""

from functools import lru_cache

import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import KFold

from edumesh.data import challenge_frames, country_codes


MALE_SECONDARY = "Combined total net enrolment rate, secondary, male"
FEMALE_SECONDARY = "Combined total net enrolment rate, secondary, female"
MALE_PRIMARY = "Combined total net enrolment rate, primary, male"
FEMALE_PRIMARY = "Combined total net enrolment rate, primary, female"
LAYS = "Learning-Adjusted Years of School"
NO_FORMAL = "Share of population with no formal education, 1820-2020"


def flag_threshold(value, threshold, direction, *, usable=True):
    if not usable or value is None or pd.isna(value):
        return "UNKNOWN"
    if direction not in ("high_bad", "low_bad"):
        raise ValueError("Invalid threshold direction")
    flagged = value >= threshold if direction == "high_bad" else value <= threshold
    return "FLAGGED" if flagged else "NOT_FLAGGED"


@lru_cache(maxsize=2)
def lcg_features(strict=False):
    """Latest historical LAYS and paired secondary NER, one row per country."""
    frames = challenge_frames()
    codes = country_codes()
    lays = frames["learning_adjusted_years.csv"]
    lays = lays[lays.Code.isin(codes) & lays.Year.between(2017, 2020) & lays[LAYS].notna()]
    lays = lays.sort_values("Year").drop_duplicates("Code", keep="last")
    gender = frames["gender_edu_gap.csv"]
    gender = gender[
        gender.Code.isin(codes) & gender.Year.ge(2013)
        & gender[MALE_SECONDARY].notna() & gender[FEMALE_SECONDARY].notna()
    ]
    if strict:
        gender = gender[gender.Year.le(2020)]
    gender = gender.sort_values("Year").drop_duplicates("Code", keep="last")
    merged = lays[["Code", "Entity", "Year", LAYS]].merge(
        gender[["Code", "Year", MALE_SECONDARY, FEMALE_SECONDARY]],
        on="Code", suffixes=("_lays", "_ner"), validate="one_to_one",
    )
    merged = merged.rename(columns={
        "Code": "country_code", "Entity": "country", "Year_lays": "lays_year",
        "Year_ner": "ner_year", LAYS: "lays",
        MALE_SECONDARY: "secondary_ner_male", FEMALE_SECONDARY: "secondary_ner_female",
    })
    merged["secondary_ner"] = (merged.secondary_ner_male + merged.secondary_ner_female) / 2
    merged["year_gap"] = (merged.lays_year - merged.ner_year).abs()
    if strict:
        merged = merged[merged.year_gap.le(2)]
    return merged.sort_values("country_code").reset_index(drop=True)


@lru_cache(maxsize=2)
def fit_lcg(strict=False):
    rows = lcg_features(strict).copy()
    if len(rows) < 10 or rows.secondary_ner.nunique() < 2:
        raise ValueError("Insufficient historical LCG observations")
    x = sm.add_constant(rows[["secondary_ner"]], has_constant="add")
    fit = sm.OLS(rows.lays, x).fit(cov_type="HC3")
    rows["expected_lays"] = fit.predict(x)
    rows["lcg_years"] = rows.lays - rows.expected_lays

    folds = KFold(n_splits=5, shuffle=True, random_state=42)
    actual = rows.lays.to_numpy()
    feature = rows[["secondary_ner"]].to_numpy()
    held_out = np.empty(len(rows))
    for train, test in folds.split(feature):
        held_out[test] = LinearRegression().fit(feature[train], actual[train]).predict(feature[test])
    summary = {
        "status": "VALIDATED_HISTORICAL",
        "sample": len(rows),
        "intercept": float(fit.params["const"]),
        "slope": float(fit.params["secondary_ner"]),
        "r_squared": float(fit.rsquared),
        "in_sample_mae_years": float(mean_absolute_error(actual, rows.expected_lays)),
        "held_out_r_squared": float(r2_score(actual, held_out)),
        "held_out_mae_years": float(mean_absolute_error(actual, held_out)),
        "below_minus_one_year": int(rows.lcg_years.le(-1).sum()),
        "filter": "as_of_2020_gap_2" if strict else "historical_mixed_year_replication",
        "source_refs": ["data/raw/gender_edu_gap.csv", "data/raw/learning_adjusted_years.csv"],
        "limitations": "Historical cross-country association; not a causal effect or local funding rule.",
    }
    return summary, rows


def _latest(frame, code, column, *, as_of=2020, earliest=None):
    rows = frame[frame.Code.eq(code) & frame.Year.le(as_of) & frame[column].notna()]
    if earliest is not None:
        rows = rows[rows.Year.ge(earliest)]
    if rows.empty:
        return None, None
    row = rows.sort_values("Year").iloc[-1]
    return float(row[column]), int(row.Year)


def country_profile(code, *, as_of=2020):
    if as_of != 2020:
        raise ValueError("Country profile currently supports only the validated 2020 historical snapshot")
    if code not in country_codes():
        raise ValueError(f"Unknown country/territory code: {code}")
    frames = challenge_frames()
    benchmark, fitted = fit_lcg()
    row = fitted[fitted.country_code.eq(code)]
    if row.empty:
        lays, lays_year = _latest(frames["learning_adjusted_years.csv"], code, LAYS, as_of=as_of)
        ner, ner_year, expected, gap = None, None, None, None
    else:
        r = row.iloc[0]
        lays, lays_year = float(r.lays), int(r.lays_year)
        ner, ner_year = float(r.secondary_ner), int(r.ner_year)
        expected, gap = float(r.expected_lays), float(r.lcg_years)
    access, access_year = _latest(frames["basic_edu_share.csv"], code, NO_FORMAL, as_of=as_of)
    gender = frames["gender_edu_gap.csv"]
    gender = gender[gender.Code.eq(code) & gender.Year.le(as_of)]
    paired = gender[gender[MALE_SECONDARY].notna() & gender[FEMALE_SECONDARY].notna()]
    paired = paired.sort_values("Year")
    latest = paired.iloc[-1] if not paired.empty else None
    male = float(latest[MALE_SECONDARY]) if latest is not None else None
    female = float(latest[FEMALE_SECONDARY]) if latest is not None else None
    sex_gap = female - male if latest is not None else None
    primary = None
    transition = None
    if latest is not None:
        same = paired[paired.Year.eq(latest.Year)]
        if not same.empty and pd.notna(latest[MALE_PRIMARY]) and pd.notna(latest[FEMALE_PRIMARY]):
            primary = (float(latest[MALE_PRIMARY]) + float(latest[FEMALE_PRIMARY])) / 2
            transition = primary - (male + female) / 2
    out = frames["out_of_school_children.csv"]
    male_oos = "Out-of-school children, adolescents and youth of primary and secondary school age, male (number)"
    female_oos = "Out-of-school children, adolescents and youth of primary and secondary school age, female (number)"
    oos_rows = out[out.Code.eq(code) & out.Year.le(as_of) & out[male_oos].notna() & out[female_oos].notna()]
    oos_row = oos_rows.sort_values("Year").iloc[-1] if not oos_rows.empty else None
    oos = int(oos_row[male_oos] + oos_row[female_oos]) if oos_row is not None else None
    return {
        "code": code,
        "country": str(frames["learning_adjusted_years.csv"].loc[
            frames["learning_adjusted_years.csv"].Code.eq(code), "Entity"
        ].iloc[0]) if frames["learning_adjusted_years.csv"].Code.eq(code).any() else code,
        "access_no_formal_pct": access, "access_year": access_year,
        "lays": lays, "lays_year": lays_year,
        "secondary_ner": ner, "secondary_ner_year": ner_year,
        "secondary_ner_male": male, "secondary_ner_female": female,
        "primary_ner": primary, "transition_gap_pp": transition,
        "gender_gap_pp": sex_gap,
        "out_of_school_count": oos,
        "out_of_school_year": int(oos_row.Year) if oos_row is not None else None,
        "expected_lays": expected, "lcg_years": gap,
        "flags": {
            "access": flag_threshold(access, 25, "high_bad", usable=access_year is not None and access_year >= as_of - 10),
            "transition": flag_threshold(transition, 30, "high_bad"),
            "learning": flag_threshold(gap, -1, "low_bad"),
            "equity": flag_threshold(abs(sex_gap) if sex_gap is not None else None, 5, "high_bad"),
        },
        "benchmark": benchmark,
        "data_status": "SOURCE_EXTRACT",
        "limitations": "Historical screening only; local institution evidence is required for investments.",
    }
