import json
import os
import re
import subprocess

import pandas as pd
import streamlit as st

from gisapp.common import ROOT, database_ok, have_mapserver, page_header, pg_dsn, status

page_header("OGC map services: WMS, WFS, WMTS", "Project 13", "MapServer 8, MapProxy, GeoServer REST")
MS = ROOT / "projects" / "13_ogc_services_mapserver_geoserver" / "mapserver"
dsn = pg_dsn()
ok, msg = database_ok(dsn)
live = ok and have_mapserver()


def mapserv(query: str) -> tuple[str, bytes]:
    host = re.search(r"host=(\S+)", dsn or "")
    env = dict(os.environ, PGHOST=host.group(1) if host else "localhost", MAPSERVER_CONFIG_FILE=str(MS / "mapserver.conf"),
               REQUEST_METHOD="GET", QUERY_STRING="map=PLRA&" + query)
    out = subprocess.run(["mapserv"], env=env, cwd=MS, capture_output=True, check=True, timeout=30).stdout
    head, _, body = out.partition(b"\r\n\r\n")
    return head.decode(), body


if live:
    status("tested", f"Live: MapServer is reading the PostGIS database ({msg}). Six service tests pass in CI.")
else:
    status("info", "Live requests need MapServer and PostGIS, which the Docker image provides "
                   "(`docker compose up streamlit`). On Streamlit Cloud this page shows the requests and the mapfile.")

BBOX = "431200,3492400,431870,3493003"
reqs = {
    "WMS GetMap": f"SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=ortho,parcel&STYLES=&CRS=EPSG:32643&BBOX={BBOX}&WIDTH=800&HEIGHT=720&FORMAT=image/png",
    "WFS GetFeature (filter)": "SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=parcel&OUTPUTFORMAT=geojson"
                               "&FILTER=<Filter><PropertyIsEqualTo><ValueReference>khewat_no</ValueReference><Literal>{k}</Literal></PropertyIsEqualTo></Filter>",
    "WMS GetCapabilities": "SERVICE=WMS&VERSION=1.3.0&REQUEST=GetCapabilities",
}
t1, t2, t3, t4 = st.tabs(["WMS map", "WFS query", "Capabilities", "Configuration"])
with t1:
    layers = st.multiselect("Layers", ["ortho", "parcel"], ["ortho", "parcel"])
    q = reqs["WMS GetMap"].replace("ortho,parcel", ",".join(layers) or "parcel")
    st.code(f"GET /cgi-bin/mapserv?{q}", language="http")
    if live and layers:
        head, body = mapserv(q)
        st.image(body, caption="Rendered by MapServer from PostGIS (current parcels only, labelled by khasra)")
with t2:
    k = st.number_input("Khewat number", 1, 66, 12)
    q = reqs["WFS GetFeature (filter)"].format(k=k)
    st.code(f"GET /cgi-bin/mapserv?{q}", language="http")
    if live:
        fc = json.loads(mapserv(q)[1])
        st.dataframe(pd.DataFrame([f["properties"] for f in fc["features"]]), hide_index=True, width="stretch")
with t3:
    if live:
        st.code(mapserv(reqs["WMS GetCapabilities"])[1].decode()[:6000], language="xml")
    else:
        st.code(f"GET /cgi-bin/mapserv?{reqs['WMS GetCapabilities']}", language="http")
with t4:
    st.markdown("**MapServer mapfile** (WMS, WFS and OGC API Features from one file)")
    st.code((MS / "plra.map").read_text(), language="text")
    st.markdown("**MapProxy**: cached WMTS tiles in front of the WMS")
    st.code((MS / "mapproxy.yaml").read_text(), language="yaml")
    gs = ROOT / "projects" / "13_ogc_services_mapserver_geoserver" / "geoserver"
    for f in sorted(gs.glob("*.py")):
        with st.expander(f"GeoServer REST publishing: {f.name} (untested: no GeoServer image here)"):
            st.code(f.read_text(), language="python")
