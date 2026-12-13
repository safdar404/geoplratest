"""MapServer (WMS, WFS, OGC API Features) and MapProxy (WMTS) against the PostGIS database of project 10.
Skipped when mapserv or the database is not available."""
import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import psycopg
import pytest
from PIL import Image

HERE = Path(__file__).resolve().parents[1]
MS = HERE / "mapserver"
sys.path.insert(0, str(HERE.parent / "10_postgis_lrmis_db"))
import load_lrmis  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("mapserv") is None, reason="MapServer not installed")


@pytest.fixture(scope="module", autouse=True)
def database():
    try:
        conn = psycopg.connect(load_lrmis.DSN, autocommit=True, connect_timeout=3)
    except psycopg.OperationalError:
        pytest.skip("no PostGIS database")
    load_lrmis.run_sql(conn)
    load_lrmis.load(conn)
    conn.close()


def mapserv(query: str) -> tuple[str, bytes]:
    env = dict(os.environ, PGHOST=os.environ.get("PGHOST", "localhost"), MAPSERVER_CONFIG_FILE=str(MS / "mapserver.conf"), REQUEST_METHOD="GET",
               QUERY_STRING="map=PLRA&" + query)
    out = subprocess.run(["mapserv"], env=env, cwd=MS, capture_output=True, check=True).stdout
    head, _, body = out.partition(b"\r\n\r\n")
    return head.decode(), body


def test_wms_capabilities_lists_layers():
    head, body = mapserv("SERVICE=WMS&VERSION=1.3.0&REQUEST=GetCapabilities")
    assert b"<Name>parcel</Name>" in body and b"<Name>ortho</Name>" in body and b"EPSG:32643" in body


def test_wms_getmap_returns_png():
    head, body = mapserv("SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=ortho,parcel&STYLES=&CRS=EPSG:32643"
                         "&BBOX=431200,3492400,431870,3493003&WIDTH=400&HEIGHT=360&FORMAT=image/png")
    assert "image/png" in head
    assert Image.open(io.BytesIO(body)).size == (400, 360)


def test_wfs_geojson_only_current_parcels():
    _, body = mapserv("SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=parcel&OUTPUTFORMAT=geojson")
    fc = json.loads(body)
    assert len(fc["features"]) == 132
    assert {"khasra_no", "khewat_no", "area_m2"} <= set(fc["features"][0]["properties"])


def test_wfs_filter_by_attribute():
    _, body = mapserv("SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=parcel&OUTPUTFORMAT=geojson"
                      "&FILTER=<Filter><PropertyIsEqualTo><ValueReference>khasra_no</ValueReference>"
                      "<Literal>41//8</Literal></PropertyIsEqualTo></Filter>")
    assert [f["properties"]["khasra_no"] for f in json.loads(body)["features"]] == ["41//8"]


def test_wms_getfeatureinfo_identifies_parcel():
    # pixel in the middle of a 50 m box centred on khasra 41//8's interior point
    with psycopg.connect(load_lrmis.DSN) as c:
        e, n = c.execute("SELECT ST_X(p), ST_Y(p) FROM (SELECT ST_PointOnSurface(geom) p FROM lrmis.parcel "
                         "WHERE khasra_no='41//8' AND valid_to IS NULL) s").fetchone()
    bbox = f"{e - 25},{n - 25},{e + 25},{n + 25}"
    _, body = mapserv(f"SERVICE=WMS&VERSION=1.3.0&REQUEST=GetFeatureInfo&LAYERS=parcel&QUERY_LAYERS=parcel&STYLES="
                      f"&CRS=EPSG:32643&BBOX={bbox}&WIDTH=100&HEIGHT=100&I=50&J=50&INFO_FORMAT=geojson")
    assert b"41//8" in body


def test_mapproxy_wmts_tile():
    pytest.importorskip("mapproxy")
    from mapproxy.wsgiapp import make_wsgi_app
    from werkzeug.test import Client
    os.environ["MAPSERVER_CONFIG_FILE"] = str(MS / "mapserver.conf")
    os.environ.setdefault("PGHOST", "localhost")
    cwd = os.getcwd()
    os.chdir(MS)
    try:
        c = Client(make_wsgi_app(str(MS / "mapproxy.yaml")))
        caps = c.get("/wmts/1.0.0/WMTSCapabilities.xml")
        assert caps.status_code == 200 and b"ortho_parcels" in caps.data
        tile = c.get("/wmts/ortho_parcels/utm43n/1/0/0.jpeg")
        assert tile.status_code == 200 and Image.open(io.BytesIO(tile.data)).size == (256, 256)
    finally:
        os.chdir(cwd)
