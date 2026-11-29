"""Strict local registry validation and immutable snapshot construction."""

from decimal import Decimal, InvalidOperation
import hashlib
import json
import re

from edumesh.optimizer import LEVELS


YEAR = re.compile(r"^(\d{4})-(\d{2})$")
ROLE_LEVEL = {
    "rural_primary": "primary", "urban_primary": "primary",
    "secondary": "secondary", "college": "college", "tvet": "tvet", "higher": "higher",
}


def _integer(value, *, optional=False):
    if value is None or str(value).strip() == "":
        if optional:
            return None
        raise ValueError("A whole number is required")
    text = str(value).strip()
    if not re.fullmatch(r"\d+", text):
        raise ValueError("Enter a nonnegative whole number")
    return int(text)


def _decimal(value, *, optional=False):
    if value is None or str(value).strip() == "":
        if optional:
            return None
        raise ValueError("A number is required")
    try:
        number = Decimal(str(value).strip())
    except InvalidOperation as error:
        raise ValueError("Enter a valid number") from error
    if not number.is_finite() or number < 0:
        raise ValueError("Enter a finite nonnegative number")
    return number


def _boolean(value):
    if type(value) is bool:
        return value
    if isinstance(value, str) and value.strip().lower() in ("true", "false"):
        return value.strip().lower() == "true"
    raise ValueError("Use true or false")


def _year(value):
    match = YEAR.fullmatch(str(value).strip())
    if not match or (int(match.group(1)) + 1) % 100 != int(match.group(2)):
        raise ValueError("Use a fiscal year such as 2026-27")
    return str(value).strip()


def validate_registry(tables, *, mode="SIMULATED", budget_salary_bdt=None):
    if mode not in ("SIMULATED", "LIVE"):
        raise ValueError("Invalid registry mode")
    if not isinstance(tables, dict):
        raise ValueError("Registry must contain named tables")
    errors, warnings = [], []
    institutions, facilities, research, assets = [], [], [], []
    ids, facility_ids, asset_ids = set(), set(), set()

    def fail(table, row_number, institution_id, field, message):
        errors.append({"table": table, "row": row_number, "institution_id": institution_id,
                       "field": field, "message": message})

    raw_institutions = tables.get("institutions", [])
    if not raw_institutions:
        fail("institutions", 0, "", "institution_id", "At least one institution is required")
    for index, record in enumerate(raw_institutions, start=2):
        pid = str(record.get("institution_id", "")).strip()
        if not pid or pid in ids:
            fail("institutions", index, pid, "institution_id", "Institution ID is missing or duplicated")
        ids.add(pid)
        row = {"institution_id": pid, "name": str(record.get("name", "")).strip(),
               "country_code": str(record.get("country_code", "")).strip().upper(),
               "district_code": str(record.get("district_code", "")).strip(),
               "education_level": str(record.get("education_level", "")).strip().lower(),
               "institution_type": str(record.get("institution_type", "")).strip().lower(),
               "currency": str(record.get("currency", "")).strip().upper(),
               "source_id": str(record.get("source_id", "")).strip(),
               "planning_role": str(record.get("planning_role", "")).strip().lower(),
               "verified_by": str(record.get("verified_by", "")).strip(),
               "data_status": str(record.get("data_status", "")).strip().upper()}
        for field in ("name", "country_code", "district_code", "institution_type"):
            if not row[field]:
                fail("institutions", index, pid, field, "This field is required")
        if row["education_level"] not in LEVELS:
            fail("institutions", index, pid, "education_level", "Use primary, secondary, college, tvet or higher")
        if row["planning_role"] and ROLE_LEVEL.get(row["planning_role"]) != row["education_level"]:
            fail("institutions", index, pid, "planning_role", "Planning role must match this education level")
        if not re.fullmatch(r"[A-Z]{3}", row["currency"]):
            fail("institutions", index, pid, "currency", "Use a 3-letter ISO currency code such as USD, EUR or BDT")
        if not row["verified_by"]:
            fail("institutions", index, pid, "verified_by", "Record who checked this row")
        if mode == "LIVE" and (row["data_status"] == "SIMULATED" or not row["source_id"]):
            fail("institutions", index, pid, "source_id", "LIVE records require a source ID and non-simulated status")
        for field in ("fiscal_year",):
            try:
                row[field] = _year(record.get(field))
            except ValueError as error:
                fail("institutions", index, pid, field, str(error))
        for field in ("enrolment", "capacity", "school_age_demand", "locked_salary"):
            try:
                row[field] = _integer(record.get(field), optional=field == "school_age_demand")
            except ValueError as error:
                fail("institutions", index, pid, field, str(error))
        try:
            row["teacher_fte"] = _decimal(record.get("teacher_fte"))
        except ValueError as error:
            fail("institutions", index, pid, "teacher_fte", str(error))
        institutions.append(row)

    known_ids = {row["institution_id"] for row in institutions}
    institution_periods = {row["institution_id"]: row.get("fiscal_year") for row in institutions}
    for index, record in enumerate(tables.get("facilities", []), start=2):
        fid = str(record.get("facility_id", "")).strip()
        pid = str(record.get("institution_id", "")).strip()
        if not fid or fid in facility_ids:
            fail("facilities", index, pid, "facility_id", "Facility ID is missing or duplicated")
        facility_ids.add(fid)
        if pid not in known_ids:
            fail("facilities", index, pid, "institution_id", "Unknown institution")
        row = {"facility_id": fid, "institution_id": pid,
               "facility_type": str(record.get("facility_type", "")).strip(),
               "safety_status": str(record.get("safety_status", "")).strip(),
               "source_id": str(record.get("source_id", "")).strip()}
        if not row["source_id"]:
            fail("facilities", index, pid, "source_id", "Facility source is required")
        try:
            row["period"] = _year(record.get("period"))
            if pid in institution_periods and row["period"] != institution_periods[pid]:
                fail("facilities", index, pid, "period", "Facility period differs from institution fiscal year")
        except ValueError as error:
            fail("facilities", index, pid, "period", str(error))
        try:
            row["functional"] = _boolean(record.get("functional"))
        except ValueError as error:
            fail("facilities", index, pid, "functional", str(error))
        for field in ("available_hours", "used_hours", "safe_seats", "repair_cost_bdt", "remaining_life_years"):
            try:
                row[field] = _integer(record.get(field))
            except ValueError as error:
                fail("facilities", index, pid, field, str(error))
        if isinstance(row.get("used_hours"), int) and isinstance(row.get("available_hours"), int):
            if row["used_hours"] > row["available_hours"]:
                fail("facilities", index, pid, "used_hours", "Used hours exceed available hours")
        facilities.append(row)

    higher_ids = {row["institution_id"] for row in institutions if row["education_level"] == "higher"}
    for index, record in enumerate(tables.get("research", []), start=2):
        pid = str(record.get("institution_id", "")).strip()
        if pid not in higher_ids:
            fail("research", index, pid, "institution_id", "Research row needs a higher education institution")
        row = {"institution_id": pid, "source_id": str(record.get("source_url", "")).strip(),
               "data_status": str(record.get("data_status", "")).strip().upper()}
        res_currency = str(record.get("currency", "")).strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", res_currency):
            fail("research", index, pid, "currency", "Use a 3-letter ISO currency code")
        try:
            row["fiscal_year"] = _year(record.get("fiscal_year"))
            row["year"] = _integer(record.get("year"))
        except ValueError as error:
            fail("research", index, pid, "year", str(error))
        for field in ("research_budget", "actual_research_spending", "total_expenditure",
                      "research_grants", "projects_completed", "phd_students", "industry_funded_rd"):
            try:
                row[field] = _integer(record.get(field))
            except ValueError as error:
                fail("research", index, pid, field, str(error))
        try:
            row["researchers_fte"] = _decimal(record.get("researchers_fte"))
        except ValueError as error:
            fail("research", index, pid, "researchers_fte", str(error))
        research.append(row)

    for index, record in enumerate(tables.get("assets", []), start=2):
        aid = str(record.get("asset_id", "")).strip()
        pid = str(record.get("institution_id", "")).strip()
        if not aid or aid in asset_ids:
            fail("assets", index, pid, "asset_id", "Asset ID is missing or duplicated")
        asset_ids.add(aid)
        if pid not in known_ids:
            fail("assets", index, pid, "institution_id", "Unknown institution")
        row = {"asset_id": aid, "institution_id": pid,
               "asset_type": str(record.get("asset_type", "")).strip().lower(),
               "source_id": str(record.get("source_id", "")).strip()}
        if not row["asset_type"]:
            fail("assets", index, pid, "asset_type", "Asset type is required")
        if not row["source_id"]:
            fail("assets", index, pid, "source_id", "Asset source is required")
        try:
            row["period"] = _year(record.get("period"))
            if pid in institution_periods and row["period"] != institution_periods[pid]:
                fail("assets", index, pid, "period", "Asset period differs from institution fiscal year")
        except ValueError as error:
            fail("assets", index, pid, "period", str(error))
        for field in ("quantity", "transferable_quantity"):
            try:
                row[field] = _integer(record.get(field))
            except ValueError as error:
                fail("assets", index, pid, field, str(error))
        for field in ("safe", "compatible"):
            try:
                row[field] = _boolean(record.get(field))
            except ValueError as error:
                fail("assets", index, pid, field, str(error))
        if (isinstance(row.get("quantity"), int) and isinstance(row.get("transferable_quantity"), int)
                and row["transferable_quantity"] > row["quantity"]):
            fail("assets", index, pid, "transferable_quantity", "Transferable stock exceeds total stock")
        if row.get("transferable_quantity", 0) and (row.get("safe") is False or row.get("compatible") is False):
            fail("assets", index, pid, "transferable_quantity", "Unsafe or incompatible stock cannot transfer")
        assets.append(row)

    periods = sorted({row.get("fiscal_year") for row in institutions if row.get("fiscal_year")})
    result = {
        "status": "INVALID" if errors else "VALID", "data_mode": "CONNECTED-SIMULATED" if mode == "SIMULATED" else "CONNECTED-OBSERVED",
        "data_status": mode, "observation_period": periods[0] if len(periods) == 1 else "MIXED" if periods else "UNKNOWN",
        "source_refs": sorted({row.get("source_id", "") for row in [*institutions, *facilities, *research, *assets]
                               if row.get("source_id")}),
        "errors": errors, "warnings": warnings, "capacity": [], "needs": [],
        "snapshot_id": None, "records": None,
    }
    if errors:
        return result
    for row in institutions:
        demand = row["school_age_demand"]
        seats = row["capacity"]
        gap = max(0, demand - seats) if demand is not None else None
        flag = "UNKNOWN" if gap is None else "FLAGGED" if gap > 0 else "NOT_FLAGGED"
        result["capacity"].append({
            "institution_id": row["institution_id"], "name": row["name"],
            "education_level": row["education_level"], "district_code": row["district_code"],
            "demand": demand, "safe_seats": seats, "shortage": gap,
            "flag": flag, "data_status": mode,
        })
        if gap is None:
            result["needs"].append({"institution_id": row["institution_id"],
                                    "flag": "UNKNOWN", "message": "Demand is missing; verify it before judging capacity."})
        elif gap:
            result["needs"].append({"institution_id": row["institution_id"],
                                    "flag": "FLAGGED", "message": f"Seat shortage of {gap}; inspect repair, sharing and expansion alternatives."})
    payroll = sum(row["locked_salary"] for row in institutions)
    result["payroll_bdt"] = payroll
    if budget_salary_bdt is not None and payroll != budget_salary_bdt:
        message = (f"Institution salary lines total {payroll:,} BDT; budget salary is "
                   f"{budget_salary_bdt:,} BDT. A verified scope residual or complete registry is needed.")
        if mode == "LIVE":
            fail("institutions", 0, "", "locked_salary", message)
            result["status"] = "INVALID"
            result["capacity"] = []
            result["needs"] = []
            return result
        result["warnings"].append(message)
    if mode == "SIMULATED":
        result["warnings"].append("Simulated institution records; no real facility is verified by this demo.")
    if any(row["school_age_demand"] is None for row in institutions):
        result["warnings"].append("Some institutions lack demand; their capacity status is UNKNOWN.")
    normalized = {"institutions": institutions, "facilities": facilities,
                  "research": research, "assets": assets}
    fingerprint = hashlib.sha256(json.dumps({"mode": mode, "records": normalized},
                                            sort_keys=True, default=str).encode()).hexdigest()
    result["snapshot_id"] = "SNAP-" + fingerprint[:12].upper()
    result["records"] = normalized
    return result
