import io

import geopandas as gpd
import streamlit as st

import parcel_qa as qa
from gisapp.share import qp, task_actions
from gisapp.common import AMBER, DATA, PINK, add_highlight, add_parcels, base_map, page_header, show_map, status

page_header("Cadastral parcel QA", "Project 01", "GeoPandas, Shapely")
status("tested", "Tested: finds all 8 planted errors; the clean reference passes. Same rules as the PostGIS, .NET and ArcPy versions.")

layer = st.radio("Dataset", ["parcel", "parcel_truth"], horizontal=True,
                 index=["parcel", "parcel_truth"].index(qp("dataset", "parcel")) if qp("dataset", "parcel") in ("parcel", "parcel_truth") else 0,
                 format_func=lambda x: {"parcel": "Contractor delivery (with errors)", "parcel_truth": "Clean reference"}[x])
c1, c2, c3 = st.columns(3)
tol = c1.slider("Area tolerance (%)", 1, 20, min(20, max(1, qp("tol", 5)))) / 100
qa.MIN_OVERLAP_M2 = c2.number_input("Minimum overlap (m²)", 0.5, 50.0, min(50.0, max(0.5, qp("overlap", 5.0))))
qa.MIN_GAP_M2 = c3.number_input("Minimum gap (m²)", 1.0, 100.0, min(100.0, max(1.0, qp("gap", 12.0))))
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
    c.metric(rule.replace("_", " ").capitalize(), int((issues.rule == rule).sum()))

m = base_map()
add_parcels(m, p)
add_highlight(m, issues[issues.severity == "error"], PINK, "Errors", fields=["rule", "khasra_no", "detail"])
add_highlight(m, issues[issues.severity == "warning"], AMBER, "Warnings", fields=["rule", "khasra_no", "detail"], fill_opacity=.35)
m._gs_legend = {"Error": PINK, "Warning (area)": AMBER}
m._gs_title = "Parcel QA: " + ("contractor delivery" if layer == "parcel" else "clean reference")
show_map(m, f"qa_{layer}")
st.subheader("Issue register")
left, right = st.columns([4, 1])
with left:
    st.dataframe(issues.drop(columns="geometry"), hide_index=True, width="stretch")
with right:
    buf = io.BytesIO()
    issues.drop(columns="geometry").to_csv(buf, index=False)
    st.download_button("Download QA report (CSV)", buf.getvalue(), "qa_report.csv", "text/csv")

task_actions("Parcel QA, " + ("contractor delivery" if layer == "parcel" else "clean reference"),
             {"parcels checked": len(p), "errors": int((issues.severity == "error").sum()),
              "warnings": int((issues.severity == "warning").sum()), "area tolerance": f"{tol:.0%}"},
             tables={"Issue register": issues}, geo={"qa_issues": issues, "parcels": p}, map_key=f"qa_{layer}",
             params={"dataset": layer, "tol": round(tol * 100), "overlap": qa.MIN_OVERLAP_M2, "gap": qa.MIN_GAP_M2},
             notes="Rules: invalid geometry, duplicate khasra, missing register link, overlap, gap and area mismatch "
                   "against the record area. Same rules as the PostGIS, .NET and ArcPy versions.")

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
