from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.views.intelligence.efficiency import format_value
from mock_services import MockServices

PREVIEW = str(Path(__file__).with_name("preview.py"))
SCREENS = [
    "A1 Global overview",
    "A2 Country diagnosis",
    "A3 Institution registry",
    "A4 Budget history",
    "A5 Efficiency",
    "A6 Research and skills",
]


def open_screen(name):
    app = AppTest.from_file(PREVIEW, default_timeout=30).run()
    app.sidebar.radio[0].set_value(name).run()
    return app


def values(app):
    return {metric.label: metric.value for metric in app.metric}


def table_with(app, column):
    return next(t.value for t in app.dataframe if column in t.value.columns)


@pytest.mark.parametrize("name", SCREENS)
def test_every_screen_renders_in_mock_mode(name):
    app = open_screen(name)
    assert not app.exception
    assert not app.error
    assert len(app.header) == 1
    assert "MOCK" in app.sidebar.warning[0].value


@pytest.mark.parametrize("name", [s for s in SCREENS if not s.startswith("A3")])
def test_data_captions_show_mode_status_period_and_source(name):
    app = open_screen(name)
    captions = [c.value for c in app.caption if c.value.startswith("MOCK")]
    assert captions
    for caption in captions:
        assert "Data status:" in caption
        assert "Period:" in caption
        assert "Source:" in caption


# --- A1 ---------------------------------------------------------------------

def test_overview_world_total_with_year_and_source():
    app = open_screen("A1 Global overview")
    shown = values(app)
    assert shown["World out-of-school total (OOS)"] == "257.04 million"
    assert shown["World out-of-school rate (OOSR)"] == "UNKNOWN"
    assert any("Period: 2019" in c.value and "out_of_school" in c.value for c in app.caption)
    assert len(table_with(app, "Dataset")) == 4


def test_overview_year_and_region_filters():
    app = open_screen("A1 Global overview")
    app.slider(key="overview_years").set_value((2010, 2015)).run()
    assert any("Period: 2010–2015" in c.value for c in app.caption)
    app.multiselect(key="overview_regions").set_value(["South Asia"]).run()
    assert not app.exception


# --- A2 ---------------------------------------------------------------------

def test_bangladesh_transition_is_unknown_and_flags_have_years():
    app = open_screen("A2 Country diagnosis")
    flags = table_with(app, "Flag")
    row = flags[(flags.Country == "Bangladesh") & (flags.Flag == "Transition")].iloc[0]
    assert "UNKNOWN" in row.State
    assert row.Value == "UNKNOWN"
    assert row.Year == "UNKNOWN"
    assert len(flags) == 8
    known = flags[flags.Value != "UNKNOWN"]
    assert (known.Year != "UNKNOWN").all()


def test_diagnosis_cohort_labels_and_country_selection():
    app = open_screen("A2 Country diagnosis")
    shown = values(app)
    assert (shown["Fit observations"], shown["Complete"], shown["Transition unknown"]) == (
        "135", "88", "29")
    app.multiselect(key="diagnosis_countries").set_value(["NER"]).run()
    assert len(table_with(app, "Flag")) == 4
    app.multiselect(key="diagnosis_countries").set_value([]).run()
    assert any("at least one country" in i.value for i in app.info)


def test_model_views_label_reported_and_unavailable_results():
    app = open_screen("A2 Country diagnosis")
    assert any("Not yet reproduced" in w.value for w in app.warning)
    assert any(i.value.startswith("Unavailable.") for i in app.info)
    assert len(table_with(app, "Rule")) == 2


# --- A4 ---------------------------------------------------------------------

def test_budget_values_and_unclassified_spending():
    app = open_screen("A4 Budget history")
    shown = values(app)
    assert shown["Execution against approved (BER)"] == "80%"
    assert shown["Execution against revised (BER)"] == "88.89%"
    assert shown["Classification coverage (BCV)"] == "90%"
    assert shown["New construction share (BSC)"] == "14%"
    assert "Unclassified" in set(table_with(app, "Purpose").Purpose)
    assert table_with(app, "Approved").iloc[-1].Actual == "UNKNOWN"


def test_budget_missing_history_is_labelled():
    app = open_screen("A4 Budget history")
    app.selectbox(key="budget_level").set_value("primary").run()
    assert any("missing for the primary level" in i.value for i in app.info)
    assert len(app.metric) == 0


# --- A5 and metric library ---------------------------------------------------

def test_efficiency_acceptance_values():
    shown = values(open_screen("A5 Efficiency"))
    assert shown["Infrastructure adequacy index (IAI)"] == "64 / 100"
    assert shown["Safe seat coverage (SSC)"] == "70%"
    assert shown["Safe seat gap (SG)"] == "300 seats"
    assert shown["Infrastructure utilization rate (IUR)"] == "25%"
    assert shown["Asset underutilization ratio (AUR)"] == "75%"
    assert shown["Practical class delivery rate (PCDR)"] == "40%"
    assert shown["Practical learning ratio (PLR)"] == "20%"
    assert shown["Pupil-teacher ratio (PTR)"] == "25 per teacher"
    assert shown["Trained teacher share (TTR)"] == "75%"
    assert shown["Practical competency rate (PCS)"] == "UNKNOWN"


def test_metric_library_has_all_35_and_can_be_searched():
    library = MockServices().metric_library()["metrics"]
    assert len({m["metric_id"] for m in library}) == len(library) == 35
    app = open_screen("A5 Efficiency")
    app.text_input(key="library_search").input("RIE").run()
    assert any(e.label.startswith("RIE") for e in app.expander)
    app.text_input(key="library_search").input("no such metric").run()
    assert any("No metric matches" in i.value for i in app.info)


# --- A6 ---------------------------------------------------------------------

def test_research_acceptance_values():
    app = open_screen("A6 Research and skills")
    shown = values(app)
    expected = {
        "Research investment ratio (RIR)": "5%",
        "Research execution ratio (RER)": "66.67%",
        "Papers per real crore (RIE)": "3 per crore",
        "Prototypes per real crore (RIE)": "0.5 per crore",
        "Industry collaboration ratio (UICR)": "20%",
        "Industry funding share (IFS)": "25%",
        "Industry leverage ratio (ILR)": "0.5×",
        "Employed among traced graduates (GEP)": "75%",
        "Tracer response rate (GEP)": "80%",
    }
    assert shown == expected
    assert any("not school learning" in c.value for c in app.caption)


# --- error and empty states --------------------------------------------------

def _broken_screen_script(module_name):
    import importlib

    class BrokenServices:
        def __getattr__(self, name):
            def fail(*args):
                raise RuntimeError("service down")
            return fail

    view = importlib.import_module(f"app.views.intelligence.{module_name}")
    view.render(BrokenServices(), {"snapshot_id": "ANY"})


@pytest.mark.parametrize("module_name", [
    "overview", "diagnosis", "registry", "budget_history", "efficiency", "research_skills"])
def test_service_failure_shows_error_without_fallback(module_name):
    app = AppTest.from_function(
        _broken_screen_script, args=(module_name,), default_timeout=30).run()
    assert not app.exception
    assert "service down" in app.error[0].value
    assert len(app.metric) == 0
    assert len(app.dataframe) == 0


def _empty_efficiency_script():
    from app.views.intelligence import efficiency
    from mock_services import MockServices

    class EmptyServices(MockServices):
        def diagnose(self, snapshot_id):
            return {"warnings": [], "metrics": []}

    efficiency.render(EmptyServices(), {"snapshot_id": "ANY"})


def test_empty_result_shows_message():
    app = AppTest.from_function(_empty_efficiency_script, default_timeout=30).run()
    assert not app.exception
    assert any("No metrics" in i.value for i in app.info)


def test_unknown_snapshot_is_an_error_not_other_data():
    with pytest.raises(LookupError):
        MockServices().diagnose("SOMETHING-ELSE")


def test_formatting_keeps_zero_and_unknown_apart():
    assert format_value(0, "percent") == "0%"
    assert format_value(None, "percent") == "UNKNOWN"
    assert format_value(80_000_000, "BDT") == "8 crore BDT"
    assert format_value(40_000, "BDT") == "40,000 BDT"
