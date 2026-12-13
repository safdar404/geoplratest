import sys
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "10_postgis_lrmis_db"))
import load_lrmis  # noqa: E402
from app.main import app  # noqa: E402

PATWARI = {"X-API-Key": "patwari-demo-key"}
OFFICER = {"X-API-Key": "officer-demo-key"}


@pytest.fixture(scope="module")
def client():
    try:
        conn = psycopg.connect(load_lrmis.DSN, autocommit=True, connect_timeout=3)
    except psycopg.OperationalError:
        pytest.skip("no PostGIS database")
    load_lrmis.run_sql(conn)
    load_lrmis.load(conn)
    conn.close()
    return TestClient(app)


def test_geojson_in_wgs84(client):
    fc = client.get("/api/v1/mauza/421/parcels").json()
    assert len(fc["features"]) == 132
    lon, lat = fc["features"][0]["geometry"]["coordinates"][0][0]
    assert 74 < lon < 75 and 31 < lat < 32


def test_bbox_filter_and_validation(client):
    fc = client.get("/api/v1/mauza/421/parcels", params={"bbox": "431200,3492900,431350,3493010", "crs": 32643}).json()
    assert 0 < len(fc["features"]) < 20
    assert client.get("/api/v1/mauza/421/parcels", params={"bbox": "x"}).status_code == 400


def test_parcel_with_owners(client):
    p = client.get("/api/v1/mauza/421/parcels/41//8").json()
    assert p["khasra_no"] == "41//8" and p["owners"]
    assert abs(sum(o["share_num"] / o["share_den"] for o in p["owners"]) - 1) < 1e-9
    assert client.get("/api/v1/mauza/421/parcels/99//1").status_code == 404


def test_qa_endpoint(client):
    rules = {r["rule"] for r in client.get("/api/v1/mauza/421/qa").json()}
    assert {"overlap", "gap", "duplicate_id"} <= rules


def test_writes_need_the_right_role(client):
    body = {"mauza": 421, "khasra_no": "41//9"}
    assert client.post("/api/v1/mutations", json=body).status_code == 401
    assert client.post("/api/v1/mutations", json=body, headers=OFFICER).status_code == 403
    assert client.post("/api/v1/mutations", json={"khasra_no": "41-9"}, headers=PATWARI).status_code == 422


def test_full_partition_over_http(client):
    r = client.post("/api/v1/mutations", json={"mauza": 421, "khasra_no": "41//8"}, headers=PATWARI)
    assert r.status_code == 201
    no = r.json()["intiqal_no"]
    assert client.post("/api/v1/mutations", json={"mauza": 421, "khasra_no": "41//8"}, headers=PATWARI).status_code == 409
    parts = client.post(f"/api/v1/mutations/{no}/split", json={"share": 0.5}, headers=PATWARI).json()
    assert [p["khasra_no"] for p in parts] == ["41//8/1", "41//8/2"]
    assert client.post(f"/api/v1/mutations/{no}/approve", headers=OFFICER).status_code == 409    # QA not run yet
    assert client.post(f"/api/v1/mutations/{no}/qa", headers=PATWARI).json()["passed"]
    assert client.post(f"/api/v1/mutations/{no}/approve", headers=PATWARI).status_code == 403
    ok = client.post(f"/api/v1/mutations/{no}/approve", headers=OFFICER).json()
    assert ok["new_khasras"] == ["41//8/1", "41//8/2"]
    assert client.get("/api/v1/mauza/421/parcels/41//8").status_code == 404
    assert client.get("/api/v1/mauza/421/parcels/41//8/2").json()["history"][0]["valid_to"] is not None


def test_locate(client):
    p = client.get("/api/v1/mauza/421/parcels/41//9").json()
    import shapely.geometry as sg
    from pyproj import Transformer
    c = sg.shape(p["geometry"]).representative_point()
    e, n = Transformer.from_crs(4326, 32643, always_xy=True).transform(c.x, c.y)
    assert client.get("/api/v1/locate", params={"e": e, "n": n}).json()["khasra_no"] == "41//9"
