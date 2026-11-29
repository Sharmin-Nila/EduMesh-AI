"""Local backend adapter for the existing Streamlit view contracts."""

from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from app.demo import data as displays
from app.demo import registry
from app.demo.portfolio_registry import demo_registry
from app.services import PLANNING_FIXTURE
from edumesh.data import challenge_frames, data_inventory
from edumesh.diagnose import country_profile as historical_profile, fit_lcg
from edumesh.forecast import backtest_forecast
from edumesh.institutions import validate_registry
from edumesh.metrics import institution_metrics, research_metrics
from edumesh.scenarios import run_scenario
from edumesh.registry_planning import run_registry_plan
from edumesh.alternatives import top_alternatives
from edumesh.explain import explain_project
from edumesh.audit import record_review, review_history


@lru_cache(maxsize=1)
def _planning():
    import json
    fixture = json.loads(PLANNING_FIXTURE.read_text(encoding="utf-8"))
    specifications = {
        "baseline": {},
        "capacity": {"local_inputs": {**run_scenario()["inputs"], "rural_seats": 1050}},
        "replacement": {"force": ("A14",)},
        "reduced": {"total_crore": 95},
    }
    for name, options in specifications.items():
        run = run_scenario(**options)
        fixture[name] = _as_view(run)
    bundle = run_scenario()["resource_bundle"]
    fixture["reuse"].update({
        "required": bundle["demand"], "transferred": bundle["transferred"],
        "purchased": bundle["purchased"], "reuse_bdt": bundle["material_cost_bdt"],
        "new_bdt": bundle["all_new_material_cost_bdt"],
    })
    fixture["source"] = "V4 §24.6 fictional inputs; locally computed CP-SAT portfolio"
    return fixture


def _as_view(run):
    result = deepcopy(run["result"])
    result["verification"] = {"status": "PASSED" if result.get("verified") else "FAILED",
                              "issues": result.get("violations", [])}
    return {"data_mode": "CONNECTED-SIMULATED", "safe_seats": run["inputs"]["rural_seats"],
            "demand": run["inputs"]["rural_demand"],
            "projects": deepcopy(run["problem"]["projects"]), "result": result,
            "input_hash": result["input_hash"], "reuse": deepcopy(run["resource_bundle"]),
            "registry_snapshot_id": run.get("registry_snapshot_id"),
            "stock": run["inputs"]["stock"],
            "floors": {level: amount / 10_000_000 for level, amount in run["problem"]["floors"].items()},
            "caps": {level: amount / 10_000_000 for level, amount in run["problem"]["caps"].items()}}


class LocalServices:
    def __init__(self, context):
        self.context = context

    def global_overview(self, filters):
        result = deepcopy(displays.OVERVIEW)
        result["data_mode"] = "CONNECTED-HISTORICAL"
        result["data_status"] = "SOURCE_EXTRACT"
        inventory = data_inventory()
        result["warnings"] = [
            "Historical challenge extracts. Missing values remain missing; national figures do not establish local need.",
            f"{inventory['nonmissing_observations']:,} nonmissing source observations normalized.",
        ]
        return result

    def country_profile(self, code):
        actual = historical_profile(code)
        if code not in displays.PROFILES:
            raise LookupError(f"No display profile configured for {code}")
        result = deepcopy(displays.PROFILES[code])
        result.update(data_mode="CONNECTED-HISTORICAL", data_status="SOURCE_EXTRACT",
                      source_refs=["data/raw/learning_adjusted_years.csv", "data/raw/gender_edu_gap.csv",
                                   "data/raw/basic_edu_share.csv", "data/raw/out_of_school_children.csv"],
                      name=actual["country"], warnings=[actual["limitations"]])
        lookup = {m["metric_id"]: m for m in result["metrics"]}
        lookup["LAYS"].update(value=actual["lays"], observation_period=str(actual["lays_year"] or "UNKNOWN"))
        lookup["LCG"].update(value=actual["lcg_years"],
                             inputs={"actual": actual["lays"], "expected": actual["expected_lays"]},
                             data_status="COMPUTED" if actual["lcg_years"] is not None else "MISSING")
        lookup["TG"].update(value=actual["transition_gap_pp"],
                            data_status="COMPUTED" if actual["transition_gap_pp"] is not None else "MISSING")
        lookup["GG"].update(value=actual["gender_gap_pp"],
                            inputs={"female": actual["secondary_ner_female"],
                                    "male": actual["secondary_ner_male"]},
                            data_status="COMPUTED" if actual["gender_gap_pp"] is not None else "MISSING")
        fit = actual["benchmark"]
        result["benchmark"]["cohort"].update(observations=fit["sample"],
                                               r_squared=round(fit["r_squared"], 4))
        result["benchmark"].update(line=[[0, fit["intercept"]], [100, fit["intercept"] + 100 * fit["slope"]]],
                                    data_status="VALIDATED_HISTORICAL", source_refs=fit["source_refs"])
        result["benchmark_point"] = {"ner": actual["secondary_ner"], "lays": actual["lays"],
                                     "expected": actual["expected_lays"], "residual": actual["lcg_years"]}
        result["gender_gap"] = {"value": actual["gender_gap_pp"], "year": actual["secondary_ner_year"]}
        flag_fields = {"Access": ("access_no_formal_pct", "access_year"),
                       "Transition": ("transition_gap_pp", "secondary_ner_year"),
                       "Learning": ("lcg_years", "lays_year"),
                       "Equity": ("gender_gap_pp", "secondary_ner_year")}
        for flag in result["flags"]:
            field, year = flag_fields[flag["name"]]
            value = actual[field]
            flag.update(value=abs(value) if flag["name"] == "Equity" and value is not None else value,
                        year=actual[year], state=actual["flags"][flag["name"].lower()])
        gender = challenge_frames()["gender_edu_gap.csv"]
        rows = gender[gender.Code.eq(code) & gender.Year.le(2020)]
        for item in result["enrolment"]:
            level = item["level"].lower()
            male_field = f"Combined total net enrolment rate, {level}, male"
            female_field = f"Combined total net enrolment rate, {level}, female"
            paired = rows[rows[male_field].notna() & rows[female_field].notna()].sort_values("Year")
            if not paired.empty:
                last = paired.iloc[-1]
                item.update(male=float(last[male_field]), female=float(last[female_field]), year=int(last.Year))
            else:
                item.update(male=None, female=None, year=None)
        return result

    def registry_template(self):
        return deepcopy(registry.COLUMNS)

    def validate_registry(self, records):
        result = validate_registry(records)
        if result["status"] == "VALID":
            if self.context.get("snapshot_id") != result["snapshot_id"]:
                self.context.pop("custom_scenario", None)
                self.context["planning_preview_scenario"] = "baseline"
                self.context["plan_stale"] = True
            self.context.setdefault("validated_snapshots", {})[result["snapshot_id"]] = result
            self.context["validated_records"] = deepcopy(records)
        return result

    def ensure_demo_registry(self):
        snapshot_id = self.context.get("snapshot_id")
        existing = self.context.get("validated_snapshots", {}).get(snapshot_id)
        if existing is not None:
            records = existing.get("records") or {}
            institutions = records.get("institutions") or []
            if (institutions and all("planning_role" in row and "source_id" in row
                                     for row in institutions)
                    and "assets" in records):
                return existing
            # Streamlit keeps session_state across a source reload. Snapshots
            # produced by the earlier registry schema cannot be used by this
            # optimizer, even when their old ID is still in the session.
            self.context["legacy_registry_backup"] = deepcopy(
                self.context.get("validated_records") or records)
            self.context["registry_upgrade_notice"] = (
                "The registry format changed during this session. The bundled "
                "simulated portfolio was reloaded; validate any previous edits again."
            )
            self.context["registry_editor_refresh_required"] = True
            self.context["wizard_reset_required"] = True
            self.context["registry_draft_changed"] = False
            self.context["plan_stale"] = True
            self.context["run_id"] = None
            self.context["planning_preview_scenario"] = "baseline"
            self.context.pop("custom_scenario", None)
            self.context.pop("comparison_run", None)
        tables = demo_registry()
        result = validate_registry(tables, budget_salary_bdt=550_000_000)
        if result["status"] != "VALID":
            raise RuntimeError("The bundled demo registry did not validate")
        self.context.setdefault("validated_snapshots", {})[result["snapshot_id"]] = result
        self.context["snapshot_id"] = result["snapshot_id"]
        self.context["demo_registry_loaded"] = True
        self.context["scenario_origin"] = "DEMO"
        self.context["validated_records"] = tables
        return result

    def reset_demo_registry(self):
        """Start a fresh, complete reference scope after an explicit UI action."""
        self.context["snapshot_id"] = None
        self.context.pop("custom_scenario", None)
        self.context.pop("comparison_run", None)
        self.context["plan_stale"] = True
        self.context["run_id"] = None
        self.context["planning_preview_scenario"] = "baseline"
        self.context["scenario_origin"] = "DEMO"
        self.context["wizard_reset_required"] = True
        return self.ensure_demo_registry()

    def solve_registry_plan(self, *, selected_ids, total_crore, protected_crore,
                            commitments_crore, reserve_crore, supplemental_inputs,
                            floors, caps, project_overrides=None, force_replacement=False,
                            custom_projects=None):
        snapshot = self._snapshot(self.context.get("snapshot_id"))
        run = run_registry_plan(
            snapshot, selected_ids, total_crore=total_crore,
            protected_crore=protected_crore, commitments_crore=commitments_crore,
            reserve_crore=reserve_crore, supplemental_inputs=supplemental_inputs,
            floors=floors, caps=caps, project_overrides=project_overrides,
            force_replacement=force_replacement, custom_projects=custom_projects,
        )
        run["alternatives"] = top_alternatives(run["problem"], run["result"])
        previous = self.context.get("custom_scenario")
        if (previous and previous.get("registry_snapshot_id") == run["registry_snapshot_id"]
                and previous.get("selected_institution_ids") == run["selected_institution_ids"]
                and previous["result"].get("verified")):
            self.context["comparison_run"] = previous
        else:
            self.context.pop("comparison_run", None)
        self.context["custom_scenario"] = run
        self.context["chosen_plan"] = 0
        self.context["planning_preview_scenario"] = "custom"
        self.context["plan_stale"] = False
        self.context["run_id"] = run["result"]["input_hash"][:12]
        return run

    def _snapshot(self, snapshot_id):
        try:
            return self.context["validated_snapshots"][snapshot_id]
        except (KeyError, TypeError) as error:
            raise LookupError("Validate the current registry before viewing its metrics") from error

    def diagnose(self, snapshot_id):
        return institution_metrics(self._snapshot(snapshot_id))

    def research_skills(self, snapshot_id):
        return research_metrics(self._snapshot(snapshot_id))

    def budget_history(self, filters):
        return {"status": "UNAVAILABLE", "message":
                "The supplied datasets do not contain a verified comparable budget history by education level."}

    def metric_library(self):
        result = deepcopy(displays.LIBRARY)
        result["data_mode"] = "CONNECTED-DEFINITIONS"
        return result

    def model_results(self):
        result = deepcopy(displays.MODELS)
        forecast, _ = backtest_forecast()
        baseline, _ = fit_lcg()
        strict, _ = fit_lcg(True)
        result.update(data_mode="CONNECTED-HISTORICAL", data_status="COMPUTED",
                      source_refs=sorted(set(forecast["source_refs"] + baseline["source_refs"])),
                      warnings=["Historical validation only; no current impact or budget return is inferred."])
        result["forecast"].update(status="HISTORICAL_BACKTEST", data_status="COMPUTED",
                                  source_refs=forecast["source_refs"],
                                  note=forecast["limitations"],
                                  test_rows=forecast["test_rows"],
                                  test_countries=forecast["test_countries"],
                                  errors=[{"model": "Ridge", "mae_pp": forecast["ridge_mae_pp"]},
                                          {"model": "No change", "mae_pp": forecast["no_change_mae_pp"]},
                                          {"model": "Trend continuation", "mae_pp": forecast["trend_mae_pp"]}])
        result["robustness"].update(status="VALIDATED_HISTORICAL", data_status="COMPUTED",
                                    source_refs=baseline["source_refs"],
                                    note=baseline["limitations"],
                                    variants=[
                                        {"Rule": "Latest enrolment from 2013", "Countries": baseline["sample"],
                                         "R²": round(baseline["r_squared"], 4)},
                                        {"Rule": "Years at most 2 apart", "Countries": strict["sample"],
                                         "R²": round(strict["r_squared"], 4)},
                                    ])
        return result

    def planning_fixture(self):
        data = deepcopy(_planning())
        if custom := self.context.get("custom_scenario"):
            custom = self.active_run()
            data["custom"] = _as_view(custom)
            budget = custom["problem"]["budget"]
            data["custom_budget"] = {
                "Total": budget["total"] / 10_000_000,
                "Salary": budget["salary"] / 10_000_000,
                "Other protected costs": budget["protected"] / 10_000_000,
                "Commitments": budget["commitments"] / 10_000_000,
                "Reserve": budget["reserve"] / 10_000_000,
            }
        return data

    def solve_scenario(self, *, total_crore, seats, replacement, primary_floor,
                       protected_crore=10, commitments_crore=0, reserve_crore=5,
                       salary_crore=None):
        base = run_scenario()["inputs"]
        base["rural_seats"] = int(seats)
        floors = {**_planning()["floors"], "primary": primary_floor}
        run = run_scenario(local_inputs=base, total_crore=total_crore,
                           floors=floors, force=("A14",) if replacement else (),
                           protected_crore=protected_crore,
                           commitments_crore=commitments_crore,
                           reserve_crore=reserve_crore, salary_crore=salary_crore)
        self.context["custom_scenario"] = run
        self.context["planning_preview_scenario"] = "custom"
        self.context["planning_preview_pending"] = False
        return run

    def solve_plan(self, *, local_inputs, total_crore, salary_crore,
                   protected_crore, commitments_crore, reserve_crore,
                   floors, caps, force_replacement=False, project_overrides=None):
        run = run_scenario(
            local_inputs=local_inputs, total_crore=total_crore,
            salary_crore=salary_crore, protected_crore=protected_crore,
            commitments_crore=commitments_crore, reserve_crore=reserve_crore,
            floors=floors, caps=caps,
            force=("A14",) if force_replacement else (),
            project_overrides=project_overrides,
        )
        self.context["custom_scenario"] = run
        self.context["planning_preview_scenario"] = "custom"
        self.context["planning_preview_pending"] = False
        return run

    def _run_for(self, scenario):
        if scenario == "custom":
            return self.active_run()
        options = {
            "baseline": {},
            "capacity": {"local_inputs": {**run_scenario()["inputs"], "rural_seats": 1050}},
            "replacement": {"force": ("A14",)},
            "reduced": {"total_crore": 95},
        }
        return run_scenario(**options[scenario])

    def active_run(self):
        """Exact option selected by the officer for viewing and review."""
        run = self.context["custom_scenario"]
        choice = self.context.get("chosen_plan", 0)
        if choice == 0:
            return run
        options = run.get("alternatives", [])
        if type(choice) is not int or not 1 <= choice <= len(options):
            raise ValueError("Unknown recommendation option")
        option = options[choice - 1]
        return {**run, "result": option["result"],
                "force": option["force"], "exclude": option["exclude"],
                "option_id": option["option_id"], "option_label": option["label"]}

    def current_plan(self, scenario="baseline"):
        """Return the exact active input and solve for guided presentation."""
        return self._run_for(scenario)

    def explain_project(self, scenario, project_id):
        run = self._run_for(scenario)
        return explain_project(run["problem"], run["result"], project_id,
                               base_force=run.get("force", ()), base_exclude=run.get("exclude", ()))

    def record_review(self, scenario, reviewer, reason):
        run = self._run_for(scenario)
        if run.get("option_id"):
            if not reason.strip():
                raise ValueError("A review reason is required")
            reason = (reason.strip() + f"\nChosen option: {run['option_label']} "
                      f"({run['option_id']})")
        return record_review(problem=run["problem"], result=run["result"],
                             force=run["force"], exclude=run["exclude"],
                             snapshot_id=run.get("registry_snapshot_id", "SIMULATED-V4-REFERENCE"),
                             reviewer=reviewer, reason=reason,
                             db_path=self._review_db())

    def review_history(self):
        if "_review_tempdir" not in self.context:
            return []
        return review_history(self._review_db())

    def _review_db(self):
        """Keep public-demo reviews isolated to this browser session."""
        folder = self.context.get("_review_tempdir")
        if folder is None:
            folder = TemporaryDirectory(prefix="edumesh_reviews_")
            self.context["_review_tempdir"] = folder
        return Path(folder.name) / "reviews.sqlite3"
