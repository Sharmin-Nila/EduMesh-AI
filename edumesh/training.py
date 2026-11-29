"""Reproducible historical model reports and local artifacts."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import joblib
from sklearn.model_selection import KFold

from edumesh.data import RAW, ROOT
from edumesh.diagnose import fit_lcg, lcg_features
from edumesh.forecast import backtest_forecast, forecast_rows


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def build_artifacts(*, output_dir=None):
    target = Path(output_dir) if output_dir is not None else ROOT / "artifacts"
    curated = target / "features"
    curated.mkdir(parents=True, exist_ok=True)
    base, _ = fit_lcg()
    strict, _ = fit_lcg(True)
    forecast, model = backtest_forecast()
    lcg = lcg_features()
    forecast_data = forecast_rows().copy()
    lcg.to_parquet(curated / "lcg_features.parquet", index=False)
    forecast_data.to_parquet(curated / "forecast_features.parquet", index=False)

    folds = KFold(n_splits=5, shuffle=True, random_state=42)
    assignments = [None] * len(lcg)
    for number, (_, held_out) in enumerate(folds.split(lcg), start=1):
        for index in held_out:
            assignments[index] = number
    lcg[["country_code"]].assign(fold=assignments).to_csv(
        curated / "lcg_folds.csv", index=False)
    forecast_data[["country_code", "target_year"]].assign(
        split=forecast_data.target_year.map(
            lambda year: "train" if year <= 2012 else
            "validation" if year <= 2014 else
            "test" if year <= 2019 else "outside_backtest"
        )
    ).to_csv(curated / "forecast_splits.csv", index=False)
    model_dir = target / "forecast"
    model_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_dir / "ridge_pipeline.joblib")
    ridge = model.named_steps["ridge"]
    scaler = model.named_steps["standardscaler"]
    report = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_sha256": {
            filename: _sha256(RAW / filename)
            for filename in ("gender_edu_gap.csv", "learning_adjusted_years.csv")
        },
        "lcg": {**base, "strict_variant": strict,
                "features": ["secondary_ner"], "target": "lays",
                "preprocessing": "Paired sex rates; mean; no imputation; five shuffled country folds"},
        "forecast": {**forecast, "target": "next_year_secondary_ner",
                     "preprocessing": "StandardScaler fitted on development data only; Ridge predicts change",
                     "ridge_intercept": float(ridge.intercept_),
                     "ridge_coefficients": {name: float(value) for name, value
                                            in zip(forecast["features"], ridge.coef_)},
                     "scaler_mean": [float(value) for value in scaler.mean_],
                     "scaler_scale": [float(value) for value in scaler.scale_]},
        "unavailable_models": {
            "budget_to_learning": "No comparable validated expenditure/outcome panel",
            "infrastructure_returns": "No longitudinal local inputs and outcomes",
            "research_productivity": "No field-adjusted, lagged verified outputs",
            "peer_dea": "No comparable verified institution cohort",
        },
    }
    (target / "model_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report
