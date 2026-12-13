import io

import geopandas as gpd
import streamlit as st
from streamlit_folium import st_folium

import parcel_qa as qa
from gisapp.common import DATA, add_highlight, add_parcels, base_map, page_header, status

page_header("Cadastral parcel QA", "Project 01", "GeoPandas, Shapely")
status("tested", "Tested: finds all 8 planted errors; the clean reference passes. Same rules as the PostGIS, .NET and ArcPy versions.")

layer = st.radio("Dataset", ["parcel", "parcel_truth"], horizontal=True,
                 format_func=lambda x: {"parcel": "Contractor delivery (with errors)", "parcel_truth": "Clean reference"}[x])
c1, c2, c3 = st.columns(3)
tol = c1.slider("Area tolerance (%)", 1, 20, 5) / 100
qa.MIN_OVERLAP_M2 = c2.number_input("Minimum overlap (m²)", 0.5, 50.0, 5.0)
qa.MIN_GAP_M2 = c3.number_input("Minimum gap (m²)", 1.0, 100.0, 12.0)
qa.AREA_TOLERANCE = tol


@st.cache_data
def run(layer: str, tol: float, ov: float, gap: float):
    p, mauza, kh = qa.load(DATA / "parcels.gpkg", layer, DATA / "khewat.csv")
    if mauza is None:
        mauza = gpd.read_file(DATA / "parcels.gpkg", layer="mauza")
    return p, qa.run_qa(p, mauza, kh)


p, issues = run(layer, tol, qa.MIN_OVERLAP_M2, qa.MIN_GAP_M2)
cols = st.columns(6)
for c, rule in zip(cols, ["invalid_geometry", "duplicate_id", "no_record_link", "overlap", "gap", "area_mismatch"]):
    c.metric(rule.replace("_", " "), int((issues.rule == rule).sum()))

left, right = st.columns([3, 2])
with left:
    m = base_map()
    add_parcels(m, p)
    add_highlight(m, issues[issues.severity == "error"], "#ff2e88", "Errors", fields=["rule", "khasra_no", "detail"])
    add_highlight(m, issues[issues.severity == "warning"], "#fbbf24", "Warnings", fields=["rule", "khasra_no", "detail"], fill_opacity=.35)
    st_folium(m, height=560, use_container_width=True, returned_objects=[])
with right:
    st.dataframe(issues.drop(columns="geometry"), hide_index=True, width="stretch", height=420)
    buf = io.BytesIO()
    issues.drop(columns="geometry").to_csv(buf, index=False)
    st.download_button("Download QA report (CSV)", buf.getvalue(), "qa_report.csv", "text/csv")

with st.expander("How each rule is checked"):
    st.markdown("""| Rule | GeoPandas / Shapely |
|---|---|
| Invalid geometry | `is_valid` + `explain_validity` |
| Duplicate khasra | `duplicated("khasra_no")` |
| No record link | khewat not in the register table |
| Overlap | `sjoin(predicate="intersects")` (spatial index), then intersection area |
| Gap | mauza boundary minus `unary_union` of parcels |
| Area mismatch | geometry area vs `record_area_m2` |""")
    st.code((qa.__file__ and open(qa.__file__).read()).split("def run_qa")[0][-1600:], language="python")
