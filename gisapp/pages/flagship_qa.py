import json
import tempfile
from pathlib import Path

import geopandas as gpd
import pandas as pd
import streamlit as st

import pipeline as flagship
from gisapp.common import add_parcels, base_map, page_header, show_map, status
from gisapp.share import task_actions

page_header("Flagship A: cadastral QA pipeline", "Flagship", "GDAL/OGR or pyogrio, Fiona, GeoPandas, Shapely, Rasterio")
status("tested", "Tested end to end: 8 issues found, topology fixed automatically, 4 left for a person (record or register problems).")
st.markdown("""One run does what a district GIS cell does with a contractor's delivery:
**ingest** four formats → **enrich** from the register → **validate** → **QA** → **auto-fix** topology →
**QA again** → **girdawari check** against the image → **HTML report**.""")

if st.button("Run the pipeline", type="primary"):
    out = Path(tempfile.mkdtemp())
    with st.spinner("Running"):
        summary = flagship.run(out)
    st.session_state["pipe"] = (str(out), summary)

if "pipe" in st.session_state:
    out, summary = Path(st.session_state["pipe"][0]), st.session_state["pipe"][1]
    a, b, c = st.columns(3)
    a.metric("Issues before", sum(summary["before"].values()))
    b.metric("Issues after auto-fix", sum(summary["after"].values()), -(sum(summary["before"].values()) - sum(summary["after"].values())))
    c.metric("Girdawari flags", summary["girdawari_flags"])
    st.dataframe(pd.DataFrame({"before": summary["before"], "after": summary["after"]}).fillna(0).astype(int),
                 width="stretch")
    clean = gpd.read_file(out / "mauza_421_clean.gpkg")
    m = base_map()
    add_parcels(m, clean, colour_by="land_use", fields=("khasra_no", "khewat_no", "land_use"), name="Clean parcels")
    m._gs_title = "Pipeline output: clean parcels"
    show_map(m, "pipeline_clean")
    with st.expander("Pipeline's own QA report", expanded=False):
        st.iframe(out / "qa_report.html", height=900)
    before, after = sum(summary["before"].values()), sum(summary["after"].values())
    task_actions("Cadastral QA pipeline run",
                 {"issues before": before, "issues after auto-fix": after, "fixed automatically": before - after,
                  "girdawari flags": summary["girdawari_flags"]},
                 tables={"Issues before and after": pd.DataFrame({"before": summary["before"], "after": summary["after"]})
                         .fillna(0).astype(int).rename_axis("rule").reset_index()},
                 geo={"clean_parcels": clean}, map_key="pipeline_clean",
                 extra={"pipeline_qa_report.html": (out / "qa_report.html").read_bytes(),
                        "mauza_421_clean.gpkg": (out / "mauza_421_clean.gpkg").read_bytes()},
                 notes="Ingest, enrich from the register, validate, QA, auto-fix topology, QA again, girdawari check.")
    with st.expander("summary.json"):
        st.json(json.loads((out / "summary.json").read_text()))
