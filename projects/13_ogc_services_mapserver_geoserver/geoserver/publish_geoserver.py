"""
Publish the LRMIS layers on GeoServer through its REST API. UNTESTED in this repo's CI
(container images could not be pulled in the build environment); written for GeoServer 2.24+.

  1. workspace "plra"
  2. PostGIS datastore -> lrmis database (project 10)
  3. feature type "parcel_current" as an SQL view: only current parcel versions
  4. GeoTIFF coverage store for the orthophoto
  5. SLD style for parcels, set as the layer default
  6. GeoWebCache: tile caching for the orthophoto (served as WMTS)

    docker compose up -d                         # PostGIS + GeoServer, see docker-compose.yml
    python publish_geoserver.py --url http://localhost:8080/geoserver --user admin --password geoserver
"""
from __future__ import annotations

import argparse
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
WS = "plra"
SQL_VIEW = ("SELECT parcel_id, khasra_no, khewat_no, land_use, ROUND(ST_Area(geom)::numeric, 1) AS area_m2, geom "
            "FROM lrmis.parcel WHERE valid_to IS NULL")


class GeoServer:
    def __init__(self, url: str, user: str, password: str):
        self.rest = url.rstrip("/") + "/rest"
        self.s = requests.Session()
        self.s.auth = (user, password)

    def _call(self, method: str, path: str, ok=(200, 201), **kw):
        r = self.s.request(method, self.rest + path, timeout=60, **kw)
        if r.status_code not in ok:
            raise RuntimeError(f"{method} {path} -> {r.status_code}: {r.text[:300]}")
        return r

    def exists(self, path: str) -> bool:
        return self.s.get(self.rest + path, timeout=30).status_code == 200

    def workspace(self):
        if not self.exists(f"/workspaces/{WS}.json"):
            self._call("POST", "/workspaces", json={"workspace": {"name": WS}})

    def postgis_store(self, host: str, db: str, user: str, password: str):
        body = {"dataStore": {"name": "lrmis", "connectionParameters": {"entry": [
            {"@key": "dbtype", "$": "postgis"}, {"@key": "host", "$": host}, {"@key": "port", "$": "5432"},
            {"@key": "database", "$": db}, {"@key": "schema", "$": "lrmis"}, {"@key": "user", "$": user},
            {"@key": "passwd", "$": password}, {"@key": "Expose primary keys", "$": "true"}]}}}
        if not self.exists(f"/workspaces/{WS}/datastores/lrmis.json"):
            self._call("POST", f"/workspaces/{WS}/datastores", json=body)

    def sql_view_layer(self):
        body = {"featureType": {
            "name": "parcel_current", "nativeName": "parcel_current", "title": "Current cadastral parcels",
            "srs": "EPSG:32643", "nativeCRS": "EPSG:32643",
            "metadata": {"entry": {"@key": "JDBC_VIRTUAL_TABLE", "virtualTable": {
                "name": "parcel_current", "sql": SQL_VIEW, "escapeSql": False,
                "keyColumn": "parcel_id",
                "geometry": {"name": "geom", "type": "Polygon", "srid": 32643}}}}}}
        if not self.exists(f"/workspaces/{WS}/datastores/lrmis/featuretypes/parcel_current.json"):
            self._call("POST", f"/workspaces/{WS}/datastores/lrmis/featuretypes", json=body)

    def orthophoto(self, container_path: str):
        body = {"coverageStore": {"name": "ortho", "type": "GeoTIFF", "enabled": True,
                                  "workspace": WS, "url": f"file:{container_path}"}}
        if not self.exists(f"/workspaces/{WS}/coveragestores/ortho.json"):
            self._call("POST", f"/workspaces/{WS}/coveragestores", json=body)
            self._call("POST", f"/workspaces/{WS}/coveragestores/ortho/coverages",
                       json={"coverage": {"name": "ortho", "title": "Orthophoto 0.5 m (synthetic)", "srs": "EPSG:32643"}})

    def style(self, name: str, sld: Path, layer: str):
        if not self.exists(f"/workspaces/{WS}/styles/{name}.json"):
            self._call("POST", f"/workspaces/{WS}/styles", json={"style": {"name": name, "filename": f"{name}.sld"}})
        self._call("PUT", f"/workspaces/{WS}/styles/{name}", data=sld.read_bytes(),
                   headers={"Content-Type": "application/vnd.ogc.sld+xml"})
        self._call("PUT", f"/layers/{WS}:{layer}", json={"layer": {"defaultStyle": {"name": f"{WS}:{name}"}}})

    def tile_cache(self, layer: str):
        body = {"GeoServerLayer": {"name": f"{WS}:{layer}", "enabled": True, "mimeFormats": ["image/jpeg", "image/png"],
                                   "gridSubsets": [{"gridSetName": "EPSG:900913"}, {"gridSetName": "EPSG:4326"}]}}
        gwc = self.rest.replace("/rest", "/gwc/rest")
        r = self.s.put(f"{gwc}/layers/{WS}:{layer}.json", json=body, timeout=60)
        if r.status_code not in (200, 201):
            raise RuntimeError(f"GWC {r.status_code}: {r.text[:200]}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://localhost:8080/geoserver")
    ap.add_argument("--user", default="admin")
    ap.add_argument("--password", default="geoserver")
    ap.add_argument("--db-host", default="db", help="PostGIS host as GeoServer sees it (compose service name)")
    a = ap.parse_args()
    gs = GeoServer(a.url, a.user, a.password)
    gs.workspace()
    gs.postgis_store(a.db_host, "lrmis", "gis", "gis")
    gs.sql_view_layer()
    gs.orthophoto("/opt/data/ortho_rgb_0p5m.tif")
    gs.style("parcel_outline", HERE / "parcel.sld", "parcel_current")
    gs.tile_cache("ortho")
    base = a.url.rstrip("/")
    print("Published. Try:")
    print(f"  {base}/{WS}/wms?service=WMS&request=GetCapabilities")
    print(f"  {base}/{WS}/ows?service=WFS&version=2.0.0&request=GetFeature&typeNames={WS}:parcel_current&outputFormat=application/json&count=5")
    print(f"  {base}/gwc/service/wmts?REQUEST=GetCapabilities")


if __name__ == "__main__":
    main()
