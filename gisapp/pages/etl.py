import tempfile
from pathlib import Path

import geopandas as gpd
import pandas as pd
import streamlit as st

import pipeline
import stream_validator as sv
from gisapp.share import task_actions
from gisapp.common import AMBER, DATA, PINK, SKY, TEAL, add_parcels, base_map, page_header, show_map, status

page_header("Contractor delivery ETL and validation", "Projects 03 and 04", "GDAL/OGR, pyogrio, Fiona")
status("tested", "Tested: four files in four formats and two CRSs merge into 132 parcels in UTM 43N, matching the truth within 1 cm.")
engine = "GDAL/OGR Python bindings (osgeo)" if pipeline.etl is not None else "pyogrio (GDAL inside the wheel; osgeo not installed here)"
st.caption(f"Ingest engine on this server: **{engine}**")

delivery = DATA / "contractor_delivery"
files = sorted(f for f in delivery.iterdir() if f.suffix.lower() in (".shp", ".geojson", ".kml", ".csv"))
rows = []
for f in files:
    info = {"file": f.name, "format": {".shp": "ESRI Shapefile", ".geojson": "GeoJSON", ".kml": "KML", ".csv": "CSV with WKT"}[f.suffix]}
    if f.suffix == ".csv":
        info.update(features=len(pd.read_csv(f)), declared_crs="none (text)")
    else:
        g = gpd.read_file(f, engine="pyogrio")
        info.update(features=len(g), declared_crs=g.crs.to_string() if g.crs else "MISSING (.prj absent)")
    rows.append(info)
st.subheader("1. What the contractor delivered")
st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
st.text((delivery / "README.txt").read_text())

st.subheader("2. Merge into one layer in EPSG:32643")
if st.button("Run ingest", type="primary") or "etl_out" in st.session_state:
    out = Path(tempfile.mkdtemp())
    stats = pipeline.ingest(files, out / "merged.gpkg")
    merged = gpd.read_file(out / "merged.gpkg")
    st.session_state["etl_out"] = True
    a, b = st.columns([2, 3])
    with a:
        st.metric("Features merged", stats["features"])
        st.dataframe(merged.groupby("source_file").agg(features=("khasra_no", "count"),
                     record_area_known=("record_area_m2", "count")).reset_index(), hide_index=True, width="stretch")
        st.caption("The KML lost its record area and land use: the QA pipeline fills them from the register by khasra.")
        st.markdown("**3. Stream-validate with Fiona** (one record in memory at a time)" if sv.ENGINE == "fiona" else
                    "**3. Validate** (Fiona is not installed on this Python, so the same checks run through pyogrio)")
        v = sv.validate(out / "merged.gpkg", out / "validated.gpkg")
        st.json(dict(v))
        st.download_button("Download merged GeoPackage", (out / "merged.gpkg").read_bytes(), "merged.gpkg")
    with b:
        st.markdown("**Merged parcels, coloured by the file they came from**")
    m = base_map()
    add_parcels(m, merged, colour_by="source_file", fields=("khasra_no", "source_file"),
                palette=dict(zip(sorted(merged.source_file.unique()), [TEAL, SKY, AMBER, PINK])), fill_opacity=.4)
    m._gs_title = "Contractor delivery merged (EPSG:32643)"
    show_map(m, "etl_merged")
    per_file = merged.groupby("source_file").size().rename("features").reset_index()
    task_actions("Contractor delivery ETL",
                 {"files": len(files), "features merged": stats["features"], "valid": v.get("valid", 0),
                  "rejected": v.get("rejected", 0), "engine": "GDAL/OGR" if pipeline.etl is not None else "pyogrio"},
                 tables={"Features per file": per_file, "Validation": pd.DataFrame([dict(v)])},
                 geo={"merged_parcels": merged}, map_key="etl_merged",
                 extra={"merged_utm43n.gpkg": (out / "merged.gpkg").read_bytes()},
                 notes="Shapefile without .prj, GeoJSON in WGS 84, KML and CSV-WKT merged into one layer in WGS 84 / UTM 43N "
                       "and validated record by record.")

st.subheader("Urdu owner names in shapefiles")
st.markdown("Writing with `encoding='utf-8'` creates the `.cpg` file, so ArcGIS and QGIS show Urdu correctly instead of `????`.")
tmp = Path(tempfile.mkdtemp()) / "owners.shp"
sv.write_urdu_owners(tmp)
st.dataframe(gpd.read_file(tmp).drop(columns="geometry"), hide_index=True)

with st.expander("Same steps with command-line GDAL"):
    st.code("""ogr2ogr -f GPKG out/m.gpkg murabba_41.shp -a_srs EPSG:32643 -nln parcel          # assign the missing CRS
ogr2ogr -f GPKG -append out/m.gpkg murabba_42.geojson -t_srs EPSG:32643 -nln parcel
ogr2ogr -f GPKG -append out/m.gpkg murabba_52.csv -oo GEOM_POSSIBLE_NAMES=wkt -a_srs EPSG:32643 -nln parcel
gdal_translate -of COG -co COMPRESS=JPEG ortho_rgb_0p5m.tif out/ortho_cog.tif        # Cloud Optimized GeoTIFF""", language="bash")
