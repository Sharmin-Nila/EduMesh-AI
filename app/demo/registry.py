"""Fixed MOCK registry cases. All records and results are simulated.

Results are written out by hand. Nothing here validates or calculates.
"""

from copy import deepcopy

COLUMNS = {
    "institutions": (
        "institution_id,name,country_code,district_code,education_level,"
        "institution_type,fiscal_year,enrolment,capacity,school_age_demand,"
        "teacher_fte,locked_salary,currency,verified_by,data_status,planning_role,source_id"
    ).split(","),
    "facilities": (
        "facility_id,institution_id,period,facility_type,safety_status,functional,"
        "available_hours,used_hours,safe_seats,repair_cost_bdt,"
        "remaining_life_years,source_id"
    ).split(","),
    "research": (
        "institution_id,country_code,year,fiscal_year,research_budget,"
        "actual_research_spending,total_expenditure,currency,researchers_fte,"
        "research_grants,projects_completed,phd_students,industry_funded_rd,"
        "source_url,data_status"
    ).split(","),
    "assets": (
        "asset_id,institution_id,period,asset_type,quantity,transferable_quantity,"
        "safe,compatible,source_id"
    ).split(","),
}


def _rows(table, *lines):
    return [dict(zip(COLUMNS[table], line.split(","), strict=True)) for line in lines]


_BASE = {
    "institutions": _rows(
        "institutions",
        "DEMO-P01,Demo Rural Primary School,BGD,DEMO-RURAL,primary,school,2026-27,700,700,1000,25,80000000,BDT,demo,SIMULATED,rural_primary,DEMO-REGISTRY-01",
        "DEMO-S01,Demo Secondary School,BGD,DEMO-URBAN,secondary,school,2026-27,500,500,520,20,30000000,BDT,demo,SIMULATED,secondary,DEMO-REGISTRY-01",
        "DEMO-T01,Demo Technical Institute,BGD,DEMO-RURAL,tvet,institute,2026-27,300,320,,15,25000000,BDT,demo,SIMULATED,tvet,DEMO-REGISTRY-01",
        "DEMO-U01,Demo University,BGD,DEMO-URBAN,higher,university,2026-27,4000,4500,4200,200,150000000,BDT,demo,SIMULATED,higher,DEMO-REGISTRY-01",
    ),
    "facilities": _rows(
        "facilities",
        "DEMO-LAB-01,DEMO-S01,2026-27,science_lab,inspected_safe,true,200,50,40,200000,8,DEMO-FACILITY-01",
    ),
    "research": _rows(
        "research",
        "DEMO-U01,BGD,2026,2026-27,30000000,20000000,400000000,BDT,50,20,10,15,5000000,DEMO-RESEARCH-01,SIMULATED",
    ),
    "assets": [],
}


def _capacity(institution_id, name, level, district, demand, seats, shortage, flag):
    return {
        "institution_id": institution_id, "name": name, "education_level": level,
        "district_code": district, "demand": demand, "safe_seats": seats,
        "shortage": shortage, "flag": flag, "data_status": "SIMULATED",
    }


_COMMON = {
    "data_mode": "MOCK",
    "data_status": "SIMULATED",
    "observation_period": "2026-27",
    "source_refs": ["DEMO-REGISTRY-01", "DEMO-FACILITY-01", "DEMO-RESEARCH-01"],
}

_OTHER_CAPACITY = [
    _capacity("DEMO-S01", "Demo Secondary School", "secondary", "DEMO-URBAN", 520, 500, 20, "FLAGGED"),
    _capacity("DEMO-T01", "Demo Technical Institute", "tvet", "DEMO-RURAL", None, 320, None, "UNKNOWN"),
    _capacity("DEMO-U01", "Demo University", "higher", "DEMO-URBAN", 4200, 4500, 0, "NOT_FLAGGED"),
]

_OTHER_NEEDS = [
    {"institution_id": "DEMO-S01", "flag": "FLAGGED",
     "message": "Seat shortage of 20. Check shifts and catchment before choosing an option."},
    {"institution_id": "DEMO-T01", "flag": "UNKNOWN",
     "message": "Demand is missing. Collect it before judging capacity."},
]

_WARNINGS = [
    "Simulated records. Not observations of real institutions.",
    "DEMO-T01 has no verified demand, so its shortage is unknown.",
]


def _case_a():
    return deepcopy(_BASE), {
        **_COMMON, "status": "VALID", "snapshot_id": "DEMO-SNAPSHOT",
        "errors": [], "warnings": _WARNINGS,
        "capacity": [
            _capacity("DEMO-P01", "Demo Rural Primary School", "primary", "DEMO-RURAL", 1000, 700, 300, "FLAGGED"),
            *_OTHER_CAPACITY,
        ],
        "needs": [
            {"institution_id": "DEMO-P01", "flag": "FLAGGED",
             "message": "Seat shortage of 300. Compare repair, sharing and expansion after inspection."},
            *_OTHER_NEEDS,
        ],
    }


def _case_b():
    tables = deepcopy(_BASE)
    tables["institutions"][0]["capacity"] = "1050"
    return tables, {
        **_COMMON, "status": "VALID", "snapshot_id": "DEMO-SNAPSHOT-B",
        "errors": [], "warnings": _WARNINGS,
        "capacity": [
            _capacity("DEMO-P01", "Demo Rural Primary School", "primary", "DEMO-RURAL", 1000, 1050, 0, "NOT_FLAGGED"),
            *_OTHER_CAPACITY,
        ],
        "needs": _OTHER_NEEDS,
    }


def _case_errors():
    tables = deepcopy(_BASE)
    institutions = tables["institutions"]
    institutions[1]["institution_id"] = "DEMO-P01"
    institutions[2]["capacity"] = "-5"
    institutions[3]["verified_by"] = ""
    return tables, {
        **_COMMON, "status": "INVALID", "snapshot_id": None,
        "warnings": [], "capacity": [], "needs": [],
        "errors": [
            {"table": "institutions", "row": 3, "institution_id": "DEMO-P01",
             "field": "institution_id", "message": "Duplicate institution ID. Use a unique ID."},
            {"table": "institutions", "row": 4, "institution_id": "DEMO-T01",
             "field": "capacity", "message": "Safe seats cannot be negative. Enter 0 or more."},
            {"table": "institutions", "row": 5, "institution_id": "DEMO-U01",
             "field": "verified_by", "message": "Verification is missing. Record who verified this row."},
        ],
    }


CASES = {
    "A: rural school has 700 safe seats": _case_a(),
    "B: rural school has 1,050 safe seats": _case_b(),
    "Errors: duplicate ID, invalid value, missing verifier": _case_errors(),
}
