"""Every page of the Streamlit app renders without an exception, and the action buttons work.
Database and MapServer parts run when PG_DSN / mapserv are available (as in CI and Docker)."""
import os
import shutil

import pytest
from streamlit.testing.v1 import AppTest

PAGES = ["home", "qa", "mutation", "etl", "crops", "crs", "network", "geocoder",
         "database", "services", "webmaps", "flagship_qa", "more_code"]


def page(name: str) -> AppTest:
    at = AppTest.from_file("../streamlit_app.py", default_timeout=300)
    at.run()
    at.switch_page(f"gisapp/pages/{name}.py")
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def click(at: AppTest, label: str) -> AppTest:
    [b for b in at.button if b.label.startswith(label)][0].click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


@pytest.mark.parametrize("name", PAGES)
def test_page_renders(name):
    at = page(name)
    assert at.title, "every page has a title"


def test_qa_clean_reference_has_no_issues():
    at = page("qa")
    assert [m.value for m in at.metric] == ["1", "1", "1", "1", "1", "4"]
    at.radio[0].set_value("parcel_truth")
    at.run()
    assert all(m.value == "0" for m in at.metric)


def test_three_way_split_passes_checks():
    at = page("mutation")
    at.radio[0].set_value(3)
    at.run()
    assert not at.exception and len(at.error) == 0 and len(at.success) >= 4


def test_etl_ingest_and_pipeline():
    assert click(page("etl"), "Run ingest").metric[0].value == "132"
    metrics = {m.label: m.value for m in click(page("flagship_qa"), "Run the pipeline").metric}
    assert metrics["Issues after auto-fix"] == "4"


needs_db = pytest.mark.skipif(not os.environ.get("PG_DSN"), reason="no PG_DSN")


@needs_db
def test_database_workflow():
    at = click(page("database"), "Reset database")
    at = click(at, "Run the intiqal")
    assert at.table[0].value.iloc[-1]["step"] == "approve_intiqal"
    [s for s in at.selectbox if s.label == "Approving officer"][0].select("patwari.ali (opened it)")
    at = click(at, "Run the intiqal")
    assert "cannot approve" in at.table[0].value.iloc[-1]["result"]       # four-eyes rule held
    at = click(at, "Run it")
    assert any("Refused by the database" in s.value for s in at.success)
    at = click(at, "Run benchmark")
    assert "faster" in at.metric[-1].delta


@needs_db
@pytest.mark.skipif(shutil.which("mapserv") is None, reason="MapServer not installed")
def test_services_live():
    at = page("services")
    assert at.success and "Live" in at.success[0].value
    assert len(at.dataframe[0].value) >= 1          # WFS filtered by khewat
