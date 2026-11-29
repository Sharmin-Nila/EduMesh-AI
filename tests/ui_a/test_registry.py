from io import BytesIO
from pathlib import Path

from streamlit.testing.v1 import AppTest

from app.views.intelligence.registry import read_csv_upload, safe_csv

PREVIEW = str(Path(__file__).with_name("preview.py"))
CASE_A, CASE_B, CASE_ERRORS = 0, 1, 2


def open_registry():
    app = AppTest.from_file(PREVIEW, default_timeout=30).run()
    app.sidebar.radio[0].set_value("A3 Institution registry").run()
    return app


def load(app, index):
    box = app.sidebar.selectbox(key="demo_case")
    box.set_value(box.options[index]).run()
    app.sidebar.button(key="load_demo_case").click().run()


def validate(app):
    next(b for b in app.main.button if b.label.startswith("Validate")).click().run()


def capacity_table(app):
    return next(t.value for t in app.dataframe if "Seat shortage" in t.value.columns)


def shortage(app, institution_id):
    table = capacity_table(app)
    return table.loc[table["Institution"] == institution_id, "Seat shortage"].item()


def test_empty_registry_cannot_be_validated():
    app = open_registry()
    assert not app.exception
    assert next(b for b in app.main.button if b.label.startswith("Validate")).disabled


def test_changing_safe_seats_changes_shortage_and_snapshot():
    app = open_registry()
    load(app, CASE_A)
    validate(app)
    assert not app.exception
    assert shortage(app, "DEMO-P01") == "300"
    assert shortage(app, "DEMO-T01") == "UNKNOWN"
    assert app.session_state["context"]["snapshot_id"] == "DEMO-SNAPSHOT"

    load(app, CASE_B)
    assert not app.dataframe or all("Seat shortage" not in t.value.columns for t in app.dataframe)
    validate(app)
    assert shortage(app, "DEMO-P01") == "0"
    assert app.session_state["context"]["snapshot_id"] == "DEMO-SNAPSHOT-B"


def test_errors_are_listed_and_snapshot_is_kept():
    app = open_registry()
    load(app, CASE_ERRORS)
    validate(app)
    assert "3 problem(s)" in app.error[0].value
    errors = next(t.value for t in app.dataframe if "message" in t.value.columns)
    assert list(errors["field"]) == ["institution_id", "capacity", "verified_by"]
    assert app.session_state["context"]["snapshot_id"] == "DEMO-SNAPSHOT"
    assert all("Seat shortage" not in t.value.columns for t in app.dataframe)


def test_level_filter_limits_results():
    app = open_registry()
    load(app, CASE_A)
    validate(app)
    app.multiselect(key="registry_filter_level").set_value(["primary"]).run()
    assert list(capacity_table(app)["Institution"]) == ["DEMO-P01"]


def test_records_survive_switching_screens():
    app = open_registry()
    load(app, CASE_A)
    app.sidebar.radio[0].set_value("A5 Efficiency").run()
    app.sidebar.radio[0].set_value("A3 Institution registry").run()
    assert len(app.session_state["registry_current"]["institutions"]) == 4
    validate(app)
    assert shortage(app, "DEMO-P01") == "300"


def test_efficiency_screen_works_with_the_new_snapshot():
    app = open_registry()
    load(app, CASE_B)
    validate(app)
    app.sidebar.radio[0].set_value("A5 Efficiency").run()
    assert not app.error
    assert any(m.value == "105%" for m in app.metric)


def test_unknown_records_are_reported_as_unchecked():
    from mock_services import MockServices

    result = MockServices().validate_registry({"institutions": [{}], "facilities": [], "research": []})
    assert result["status"] == "UNAVAILABLE"


def test_upload_keeps_text_and_blanks():
    records, message = read_csv_upload(BytesIO(b"a,b\n007,\n"), ["a", "b"])
    assert message is None
    assert records == [{"a": "007", "b": ""}]


def test_upload_rejects_wrong_header():
    records, message = read_csv_upload(BytesIO(b"a,c\n1,2\n"), ["a", "b"])
    assert records is None
    assert "missing columns: b" in message and "unexpected columns: c" in message


def test_upload_rejects_extra_values_and_empty_file():
    assert read_csv_upload(BytesIO(b"a,b\n1,2,3\n"), ["a", "b"])[0] is None
    assert read_csv_upload(BytesIO(b""), ["a", "b"])[0] is None


def test_error_download_neutralises_formulas():
    text = safe_csv([{"message": "=HYPERLINK(1)"}])
    assert "'=HYPERLINK(1)" in text
