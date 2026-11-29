"""Chronologically backtested secondary-enrolment forecast, never a live claim."""

from functools import lru_cache

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from edumesh.data import challenge_frames, country_codes
from edumesh.diagnose import FEMALE_SECONDARY, MALE_SECONDARY


FEATURES = ["current", "delta1", "delta2"]


@lru_cache(maxsize=1)
def forecast_rows():
    gender = challenge_frames()["gender_edu_gap.csv"]
    gender = gender[
        gender.Code.isin(country_codes())
        & gender[MALE_SECONDARY].notna()
        & gender[FEMALE_SECONDARY].notna()
    ].copy()
    gender["ner"] = (gender[MALE_SECONDARY] + gender[FEMALE_SECONDARY]) / 2
    records = []
    for code, group in gender.groupby("Code"):
        group = group.sort_values("Year")
        if group.Year.duplicated().any():
            raise ValueError(f"Duplicate NER year for {code}")
        years = group.Year.to_numpy()
        values = group.ner.to_numpy()
        for i in range(3, len(group)):
            if not np.all(np.diff(years[i - 3:i + 1]) == 1):
                continue
            a, b, c, target = values[i - 3:i + 1]
            records.append({
                "country_code": code, "target_year": int(years[i]),
                "current": float(c), "delta1": float(c - b),
                "delta2": float(b - a), "target": float(target),
            })
    return pd.DataFrame.from_records(records, columns=["country_code", "target_year", *FEATURES, "target"])


@lru_cache(maxsize=1)
def backtest_forecast():
    rows = forecast_rows()
    train = rows[rows.target_year.le(2012)]
    validation = rows[rows.target_year.between(2013, 2014)]
    test = rows[rows.target_year.between(2015, 2019)]
    if min(len(train), len(validation), len(test)) == 0:
        raise ValueError("Historical forecast split is empty")
    # Tune only on the validation years; final test is untouched.
    candidates = (0.1, 1.0, 10.0, 100.0)
    scores = {}
    for alpha in candidates:
        model = make_pipeline(StandardScaler(), Ridge(alpha=alpha))
        model.fit(train[FEATURES], train.target - train.current)
        prediction = np.clip(validation.current + model.predict(validation[FEATURES]), 0, 100)
        scores[alpha] = float(mean_absolute_error(validation.target, prediction))
    alpha = min(candidates, key=lambda a: (scores[a], a))
    development = rows[rows.target_year.le(2014)]
    model = make_pipeline(StandardScaler(), Ridge(alpha=alpha))
    model.fit(development[FEATURES], development.target - development.current)
    prediction = np.clip(test.current + model.predict(test[FEATURES]), 0, 100)
    naive = test.current.to_numpy()
    trend = np.clip(test.current + test.delta1, 0, 100)
    summary = {
        "status": "HISTORICAL_BACKTEST",
        "features": FEATURES,
        "selected_alpha": alpha,
        "validation_mae_by_alpha": scores,
        "train_rows": len(train), "validation_rows": len(validation),
        "test_rows": len(test), "test_countries": int(test.country_code.nunique()),
        "train_target_years": [int(train.target_year.min()), int(train.target_year.max())],
        "validation_target_years": [2013, 2014], "test_target_years": [2015, 2019],
        "ridge_mae_pp": float(mean_absolute_error(test.target, prediction)),
        "ridge_rmse_pp": float(np.sqrt(mean_squared_error(test.target, prediction))),
        "no_change_mae_pp": float(mean_absolute_error(test.target, naive)),
        "trend_mae_pp": float(mean_absolute_error(test.target, trend)),
        "test_year_counts": {int(year): int(count) for year, count in test.groupby("target_year").size().items()},
        "source_refs": ["data/raw/gender_edu_gap.csv"],
        "limitations": (
            "Historical 2015–2019 backtest with uneven year coverage. "
            "No current-year forecast or causal policy effect is claimed."
        ),
    }
    return summary, model
