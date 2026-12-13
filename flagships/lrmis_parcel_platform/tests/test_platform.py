import sys
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "projects" / "10_postgis_lrmis_db"))
import load_lrmis  # noqa: E402


@pytest.fixture(scope="module")
def client():
    try:
        conn = psycopg.connect(load_lrmis.DSN, autocommit=True, connect_timeout=3)
    except psycopg.OperationalError:
        pytest.skip("no PostGIS database")
    load_lrmis.run_sql(conn)
    load_lrmis.load(conn)
    conn.close()
    import server
    return TestClient(server.app)


def test_serves_app_and_assets(client):
    r = client.get("/")
    assert r.status_code == 200 and "LRMIS parcel platform" in r.text
    assert client.get("/assets/ortho_3857.json").json()["west"] > 74
    assert client.get("/assets/ortho_3857.jpg").headers["content-type"] == "image/jpeg"


def test_sale_flow_through_platform(client):
    P, O = {"X-API-Key": "patwari-demo-key"}, {"X-API-Key": "officer-demo-key"}
    rec = client.get("/api/v1/mauza/421/parcels/41//9").json()
    seller = rec["owners"][0]
    no = client.post("/api/v1/mutations", json={"mauza": 421, "khasra_no": "41//9", "type": "bay"}, headers=P).json()["intiqal_no"]
    assert client.post(f"/api/v1/mutations/{no}/sale", json={"seller_owner_id": seller["owner_id"], "buyer_name": "Ahmad Raza",
                                                            "buyer_parentage": "s/o Mukhtar Ahmad"}, headers=P).status_code == 200
    assert client.post(f"/api/v1/mutations/{no}/qa", headers=P).json()["passed"]
    assert client.post(f"/api/v1/mutations/{no}/approve", headers=O).json()["status"] == "approved"
    owners = client.get("/api/v1/mauza/421/parcels/41//9").json()["owners"]
    assert "Ahmad Raza" in [o["name"] for o in owners] and seller["owner_id"] not in [o["owner_id"] for o in owners]
