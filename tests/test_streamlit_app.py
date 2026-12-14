"""Every page of the Streamlit app renders without an exception, and the action buttons work.
Database and MapServer parts run when PG_DSN / mapserv are available (as in CI and Docker)."""
import os
import shutil

import pytest
from streamlit.testing.v1 import AppTest

PAGES = ["home", "explorer3d", "counter", "qa", "mutation", "etl", "crops", "crs", "network", "geocoder",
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
    html = " ".join(m.value for m in at.markdown)
    assert "gs-head" in html or "gs-hero" in html, "every page has a header"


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
    assert any("Live: MapServer" in m.value for m in at.markdown)
    assert len(at.dataframe[0].value) >= 1          # WFS filtered by khewat


def test_share_link_reopens_same_inputs():
    at = AppTest.from_file("../streamlit_app.py", default_timeout=300)
    at.query_params["dataset"] = "parcel_truth"
    at.query_params["tol"] = "10"
    at.run()
    at.switch_page("gisapp/pages/qa.py")
    at.query_params["dataset"] = "parcel_truth"
    at.query_params["tol"] = "10"
    at.run()
    assert not at.exception
    assert at.radio[0].value == "parcel_truth"
    assert [s for s in at.slider if s.label.startswith("Area tolerance")][0].value == 10
    assert all(m.value == "0" for m in at.metric)


def test_task_panel_on_every_task_page():
    for name in ("home", "qa", "mutation", "crops", "network", "geocoder", "crs"):
        at = page(name)
        labels = [b.label for b in at.get("download_button")]
        assert "Generate report" in labels and "Download all (ZIP)" in labels, name


def test_report_and_zip_contents():
    import io
    import zipfile

    import geopandas as gpd
    import pandas as pd
    from shapely.geometry import box

    from gisapp.share import build_report, build_zip
    df = pd.DataFrame({"khasra_no": ["41//8"], "area_m2": [4087.04]})
    g = gpd.GeoDataFrame(df, geometry=[box(431200, 3492400, 431260, 3492460)], crs=32643)
    rep = build_report("Demo task", {"parcels": 1}, {"Table": df}, "<html>map</html>", "https://x/qa?dataset=parcel")
    assert "Muhammad Safdar" in rep and "41//8" in rep and "srcdoc" in rep and "window.print" in rep
    z = zipfile.ZipFile(io.BytesIO(build_zip("Demo task", {"parcels": 1}, {"Table": df}, {"parcels": g}, "<html/>", rep, "https://x")))
    assert {"report.html", "map.html", "summary.json", "tables/table.csv", "layers/parcels.geojson", "README.txt"} <= set(z.namelist())


def test_arazi_counter_full_workflow():
    at = page("counter")
    click(at, "Issue fard")
    assert at.session_state.arazi["fards"] == 1
    at.session_state.counter_sec = 1
    at.run()
    click(at, "Enter mutation")
    assert at.session_state.counter_sec == 2, "after entry the page moves to pending work"
    m = at.session_state.arazi["mutations"][0]
    assert m["status"] == "Entered"
    click(at, "Mark challan paid")
    click(at, "Scan seller")
    click(at, "Scan buyer")
    assert m["status"] == "Biometric verified"
    at.radio[0].set_value("ro")
    at.run()
    click(at, "Attest and update")
    assert m["status"] == "Attested" and "Bilal Ahmad" in m["result"]
    actions = [a["action"] for a in at.session_state.arazi["audit"]]
    assert actions[0] == "Fard issued" and actions[-1].startswith("Mutation attested")


def test_arazi_khasra_partition():
    from fractions import Fraction
    import gisapp.arazi as az
    at = page("counter")
    s = at.session_state.arazi
    sole = s["holdings"].groupby("khewat_no").owner_id.nunique()
    kh = int(sole[sole == 1].index[0])
    p = s["parcels"]
    khasra = p[p.khewat_no == kh].khasra_no.iloc[0]
    area = float(p[p.khasra_no == khasra].geometry.area.iloc[0])
    import streamlit as st
    st.session_state.arazi = s
    owner = int(s["holdings"][s["holdings"].khewat_no == kh].owner_id.iloc[0])
    m = az.enter_mutation("Bay", kh, owner, [{"name": "Test Buyer", "parentage": "s/o Test"}], Fraction(1, 4), 1e6, khasra, "t")
    az.pay(m, "t"); az.biometric(m, "seller", True, "t"); az.biometric(m, "buyer", True, "t")
    az.attest(m, "t")
    kids = s["parcels"][s["parcels"].khasra_no.isin(m["new_khasras"])]
    assert len(kids) == 2 and abs(kids.geometry.area.sum() - area) < 0.05
    assert abs(kids.geometry.area.iloc[0] - area / 4) < 0.05
