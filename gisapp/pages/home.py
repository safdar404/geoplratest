import json

import pandas as pd
import streamlit as st

from gisapp.hero import hero_globe
from gisapp.view3d import show_3d
from gisapp.share import task_actions
from gisapp.common import ACRE, DATA, add_highlight, add_parcels, base_map, database_ok, have_mapserver, layer, parcels, pg_dsn, show_map, table

# Screen readers and search get the headline as text; everyone sees it on the live globe below
st.markdown('<h1 class="gs-hero-sr">Land records GIS, built end to end</h1>', unsafe_allow_html=True)

p = parcels()
key = json.loads((DATA / "qa_answer_key.json").read_text())
hero_globe(p, layer("road"), key)
st.caption("All data is synthetic: no real owner, parcel or record. Not affiliated with PLRA. "
           "Source code: [github.com/safdar404/geoplratest](https://github.com/safdar404/geoplratest)")
c = st.columns(5)
c[0].metric("Parcels (khasras)", len(p))
c[1].metric("Mauza area", f"{p.area.sum() / ACRE:.0f} acres")
c[2].metric("Khewats", len(table("khewat.csv")))
c[3].metric("Owners", len(table("owner.csv")))
c[4].metric("Planted errors", len(key))

m = base_map()
add_parcels(m, p, colour_by="land_use", fields=("khasra_no", "khewat_no", "land_use", "crop"))
add_highlight(m, layer("road"), "#F4F6F5", "Roads", fields=["name"], fill_opacity=0)
m._gs_title = "Mauza 421 Nawan Kot: land use"
t2, t3 = st.tabs(["🗺️ 2D map", "🌈 3D view"])
with t2:
    show_map(m, "home_mauza")
with t3:
    show_3d(p, "land_use", "record_area_m2", fields=("khasra_no", "khewat_no", "land_use", "crop", "record_area_m2"),
            title="Mauza 421 · land use · height = record area", key="home_3d", lines=layer("road"), max_height_m=30)
left, right = st.columns([3, 2])
with left:
    st.markdown("**Planted errors** (the answer key every QA tool is tested against):")
    st.dataframe(pd.DataFrame(key), hide_index=True, width="stretch")
with right:
    st.subheader("The demo mauza")
    st.markdown("""Nawan Kot (hadbast 421): **4 murabbas × 25 killas**, each killa about 220 × 198 ft (1 acre, 8 kanal),
some split into 2-3 khasras. Shared by every page:

- 0.5 m orthophoto and a 1 m 4-band (B, G, R, NIR) image
- khewat register with owners and shares, mutation history
- roads and facilities, GNSS corner survey, a 50-mauza gazetteer
- the same parcels as a contractor delivery in Shapefile (no `.prj`), GeoJSON, KML and CSV""")
    ok, msg = database_ok(pg_dsn())
    st.markdown(f"**Running here**  \nPostGIS: {'connected, ' + msg if ok else 'not connected (' + msg + ')'}  \n"
                f"MapServer: {'installed' if have_mapserver() else 'not installed; the Docker image includes it'}")

st.subheader("Skill matrix: job description → page")
st.dataframe(pd.DataFrame([
    ("GIS platforms", "ArcGIS Pro, Enterprise, Server, Online, QGIS, GeoServer", "09 ArcPy (More code), 13 OGC services, 16-19 Web GIS"),
    ("Programming", "Python, JavaScript, SQL, C#/.NET", "01-08 Python, 16-19 JavaScript, 10-12 SQL, 15 C#"),
    ("Web GIS", "ArcGIS Maps SDK, Leaflet, OpenLayers, Mapbox GL JS", "16-19 Web GIS"),
    ("Spatial databases", "PostGIS, SQL Server Spatial, Oracle Spatial", "10 PostGIS LRMIS, 11-12 (More code)"),
    ("Data formats", "Shapefile, GeoJSON, KML, GeoTIFF, File GDB, CSV", "03-04 Data ETL"),
    ("Spatial analysis", "Buffer/overlay, spatial joins, network analysis, geocoding, CRS", "01 QA, 07 Network, 08 Geocoding, 06 CRS"),
    ("GIS services", "REST, WMS, WFS, WMTS, feature/map services", "13 OGC services, 14 REST API (PostGIS page)"),
    ("Python GIS libraries", "GeoPandas, GDAL/OGR, Shapely, Rasterio, Fiona, PyProj, ArcPy", "01, 03, 02, 05, 04, 06, 09"),
    ("Database skills", "SQL, stored procedures, spatial indexing, optimisation", "10 PostGIS: procedures, triggers, index benchmark"),
    ("Version control, DevOps", "Git, GitHub, Azure DevOps", "More code: GitHub Actions, Azure Pipelines"),
    ("Cloud and containers", "Azure, AWS, Docker", "This app's Docker image, docker compose, cloud notes"),
], columns=["Skill group", "Tools in the ad", "Where in this app"]), hide_index=True, width="stretch")

st.download_button("Download the demo parcels (GeoPackage)", (DATA / "parcels.gpkg").read_bytes(), "mauza_421_parcels.gpkg")

task_actions("Mauza 421 overview",
             {"parcels": len(p), "area acres": round(p.area.sum() / ACRE, 1), "khewats": len(table("khewat.csv")),
              "owners": len(table("owner.csv")), "planted errors": len(key)},
             tables={"Planted errors": pd.DataFrame(key), "Parcels": p.drop(columns="geometry")},
             geo={"parcels": p, "roads": layer("road"), "facilities": layer("facility")}, map_key="home_mauza",
             notes="Synthetic mauza used by every page: 4 murabbas × 25 killas in WGS 84 / UTM 43N.")
