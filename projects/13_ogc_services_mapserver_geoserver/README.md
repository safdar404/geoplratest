# 13 · OGC services: WMS, WFS, WMTS with MapServer, MapProxy and GeoServer

Publishes the PostGIS parcels (project 10) and the orthophoto as standard web services that any GIS client can use: QGIS, ArcGIS Pro, Leaflet, OpenLayers.

| Service | Server | Status |
| --- | --- | --- |
| WMS 1.3.0: GetCapabilities, GetMap, GetFeatureInfo | MapServer 8 (`mapserver/plra.map`) | tested |
| WFS 2.0: GetFeature as GeoJSON, attribute filters | MapServer 8 | tested |
| OGC API Features | MapServer 8 (`oga_enable_request`) | configured |
| WMTS and TMS tiles, cached | MapProxy (`mapserver/mapproxy.yaml`) in front of MapServer | tested |
| Same layers on GeoServer: workspace, PostGIS store, SQL-view layer, GeoTIFF store, SLD style, GeoWebCache | `geoserver/publish_geoserver.py` (REST API) + `docker-compose.yml` | **untested** (no registry access in CI) |

Only current parcel versions are published: the layer is an SQL view with `WHERE valid_to IS NULL`, so a mutation shows on the map the moment it is approved.

## Run it

```bash
python ../10_postgis_lrmis_db/load_lrmis.py              # database first
cd mapserver
export MAPSERVER_CONFIG_FILE=$PWD/mapserver.conf PGHOST=localhost   # PGHOST tells the PostGIS layer where the database is
# WMS image straight from the CLI (CGI mode)
QUERY_STRING="map=PLRA&SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=ortho,parcel&STYLES=&CRS=EPSG:32643&BBOX=431200,3492400,431870,3493003&WIDTH=800&HEIGHT=720&FORMAT=image/png" REQUEST_METHOD=GET mapserv > map.cgi
# WMTS / TMS / demo page on http://localhost:8081
mapproxy-util serve-develop mapproxy.yaml -b 0.0.0.0:8081
pytest ../tests/
```

GeoServer instead:

```bash
cd geoserver && docker compose up -d
python publish_geoserver.py --url http://localhost:8080/geoserver
```

## Requests to know

```text
WMS   ?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=parcel&CRS=EPSG:32643&BBOX=minx,miny,maxx,maxy&WIDTH=800&HEIGHT=720&FORMAT=image/png
WMS   ?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetFeatureInfo&QUERY_LAYERS=parcel&I=50&J=50&INFO_FORMAT=geojson&...
WFS   ?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=parcel&OUTPUTFORMAT=geojson&COUNT=10
WMTS  /wmts/ortho_parcels/utm43n/{TileMatrix}/{TileCol}/{TileRow}.jpeg
```

**Skills shown:** WMS, WFS, WMTS, OGC API, MapServer mapfiles, MapProxy tile caching, GeoServer REST API, SLD styling, GeoWebCache.
