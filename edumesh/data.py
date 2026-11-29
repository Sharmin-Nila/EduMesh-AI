"""Validated adapters for the four supplied challenge datasets and WDI coverage."""

from functools import lru_cache
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
EXTERNAL = ROOT / "data" / "external"

FILES = {
    "basic_edu_share.csv": {
        "Share of population with no formal education, 1820-2020": ("no_formal_edu_pct", "all", "all", "percent"),
        "Share of population with some formal education, 1820-2020": ("some_formal_edu_pct", "all", "all", "percent"),
    },
    "gender_edu_gap.csv": {
        **{
            f"Combined total net enrolment rate, {level}, {sex}": ("net_enrolment", sex, level, "percent")
            for level in ("primary", "secondary") for sex in ("male", "female")
        },
        **{
            f"Combined gross enrolment ratio for tertiary education, {sex}": ("gross_enrolment", sex, "tertiary", "percent")
            for sex in ("male", "female")
        },
    },
    "learning_adjusted_years.csv": {
        "Learning-Adjusted Years of School": ("lays_original", "all", "school", "years"),
    },
    "out_of_school_children.csv": {
        **{
            f"Out-of-school children, adolescents and youth of primary and secondary school age, {sex} (number)":
                ("out_of_school_count", sex, "primary_secondary", "persons")
            for sex in ("male", "female")
        },
    },
}


@lru_cache(maxsize=1)
def country_metadata():
    frame = pd.read_csv(EXTERNAL / "wdi" / "country_metadata.csv", encoding="utf-8-sig")
    if frame.country_code.duplicated().any():
        raise ValueError("Duplicate country code in WDI metadata")
    return frame.set_index("country_code", drop=False)


def country_codes():
    """Country/territory codes in the downloaded WDI metadata, not aggregates."""
    return set(country_metadata().index)


@lru_cache(maxsize=1)
def challenge_frames():
    frames = {}
    for filename, mapping in FILES.items():
        frame = pd.read_csv(RAW / filename, encoding="utf-8-sig")
        required = {"Entity", "Code", "Year", *mapping}
        missing = required - set(frame.columns)
        if missing:
            raise ValueError(f"{filename}: missing columns {sorted(missing)}")
        if frame.duplicated(["Entity", "Code", "Year"]).any():
            raise ValueError(f"{filename}: duplicate source key")
        frames[filename] = frame
    return frames


@lru_cache(maxsize=1)
def read_challenge():
    blocks = []
    for filename, mapping in FILES.items():
        frame = challenge_frames()[filename]
        for header, (indicator, sex, level, unit) in mapping.items():
            raw = frame[header]
            values = pd.to_numeric(raw, errors="coerce")
            if (raw.notna() & values.isna()).any():
                raise ValueError(f"{filename}: invalid numeric value in {header}")
            block = frame[["Entity", "Code", "Year"]].rename(columns={
                "Entity": "entity_name", "Code": "country_code_raw", "Year": "year",
            }).copy()
            block["indicator_id"] = indicator
            block["sex"] = sex
            block["education_level"] = level
            block["unit"] = unit
            block["value"] = values
            block["source_file"] = filename
            block["source_row"] = frame.index + 2
            block["observation_status"] = values.notna().map({True: "SOURCE_EXTRACT", False: "MISSING"})
            block["is_country"] = block.country_code_raw.isin(country_codes())
            blocks.append(block)
    return pd.concat(blocks, ignore_index=True)


@lru_cache(maxsize=1)
def wdi_coverage():
    return pd.read_csv(EXTERNAL / "wdi" / "coverage.csv", encoding="utf-8-sig")


def data_inventory():
    observations = read_challenge()
    return {
        "source_rows": {name: len(frame) for name, frame in challenge_frames().items()},
        "nonmissing_observations": int(observations.value.notna().sum()),
        "country_observations": int((observations.is_country & observations.value.notna()).sum()),
        "wdi_series_available": int((wdi_coverage().status == "OK").sum()),
        "missing_is_zero": False,
    }
