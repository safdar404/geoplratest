import io
import json
import tempfile
import zipfile
from pathlib import Path

import pandas as pd
import streamlit as st

import pipeline as flagship
from gisapp.common import page_header, status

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
    st.iframe(out / "qa_report.html", height=900)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in ("qa_report.html", "mauza_421_clean.gpkg", "summary.json"):
            z.write(out / f, f)
    st.download_button("Download report, clean GeoPackage and summary (zip)", buf.getvalue(), "cadastral_qa_run.zip")
    with st.expander("summary.json"):
        st.json(json.loads((out / "summary.json").read_text()))
