"""
Test-GeoStack: every project of the portfolio in one Streamlit app.

    streamlit run streamlit_app.py
    docker compose up streamlit            # with PostGIS and MapServer: http://localhost:8501
"""
import streamlit as st

import gisapp.common  # noqa: F401  puts every project folder on the import path before any page runs

ASSETS = "gisapp/assets/"
st.set_page_config(page_title="Test-GeoStack · Muhammad Safdar", page_icon=ASSETS + "icon.png", layout="wide",
                   initial_sidebar_state="expanded")
st.logo(ASSETS + "logo.svg", icon_image=ASSETS + "icon.svg", size="large", link="https://github.com/safdar404/geoplratest")

# Signature look: navy surfaces, teal -> sky -> violet -> pink gradient, Instrument Serif headings
st.markdown("""<style>
:root{--ink:#12263A;--paper:#F4F6F5;--line:#DCE3E0;--muted:#5B6B73;--canal:#0B7A75;--field:#3F8A3C;--wheat:#D99A1E;
      --brick:#C2412D;--water:#2B6CB0}
.block-container{padding-top:3.6rem;padding-left:2.2rem;padding-right:2.2rem;max-width:100%}
h1,h2,h3,h4{color:var(--ink);letter-spacing:-.01em}
[data-testid="stCaptionContainer"]{color:var(--muted)}
/* page header */
.gs-head{margin:.2rem 0 1rem;padding-bottom:1rem;border-bottom:1px solid var(--line)}
.gs-head h1{font-size:2rem;font-weight:700;margin:.45rem 0 .15rem;padding:0;line-height:1.2}
.gs-head p{color:var(--muted);margin:0;font-size:.92rem}
.gs-chips{display:flex;flex-wrap:wrap;gap:6px}
.gs-code{background:var(--ink);color:#fff;border-radius:5px;padding:2px 9px;font-size:.78rem;font-weight:600}
.gs-tool{background:#fff;border:1px solid var(--line);color:var(--ink);border-radius:5px;padding:2px 9px;font-size:.78rem;font-weight:500}
/* status callout */
.gs-status{display:flex;gap:12px;align-items:baseline;border:1px solid var(--line);border-left:4px solid;border-radius:6px;
  padding:9px 14px;margin:0 0 1rem;font-size:.92rem;color:var(--ink)}
.gs-status b{white-space:nowrap;font-weight:700}
/* home hero: a cadastral killa grid behind the headline */
.gs-hero{position:relative;overflow:hidden;border-radius:10px;padding:34px 36px 30px;margin-bottom:.4rem;color:#fff;
  background-color:var(--ink);
  background-image:linear-gradient(rgba(255,216,77,.16) 1px,transparent 1px),linear-gradient(90deg,rgba(255,216,77,.16) 1px,transparent 1px),
    linear-gradient(rgba(95,194,188,.10) 1px,transparent 1px),linear-gradient(90deg,rgba(95,194,188,.10) 1px,transparent 1px);
  background-size:220px 198px,220px 198px,44px 39.6px,44px 39.6px;background-position:right -1px top -1px}
.gs-hero-text{max-width:760px}
.gs-hero h1{color:#fff;font-size:2.35rem;font-weight:700;line-height:1.15;margin:0 0 .6rem;padding:0}
.gs-hero p{color:#D5DFDD;font-size:1.02rem;line-height:1.6;margin:0 0 .5rem}
.gs-hero p b{color:#fff}
.gs-hero .gs-by-line{color:#FFD84D;font-weight:600;font-size:.92rem;margin-top:.9rem}
/* metrics */
[data-testid="stMetric"]{background:#fff;border:1px solid var(--line);border-radius:8px;padding:12px 16px}
[data-testid="stMetricLabel"] p{color:var(--muted);font-size:.85rem;font-weight:500}
[data-testid="stMetricValue"]{color:var(--ink);font-weight:650;font-variant-numeric:tabular-nums}
/* containers, tabs, tables */
[data-testid="stVerticalBlockBorderWrapper"]{background:#fff}
[data-baseweb="tab-list"]{gap:4px;border-bottom:1px solid var(--line)}
[data-baseweb="tab-list"] button[aria-selected="true"] p{color:var(--canal);font-weight:650}
iframe{border-radius:8px}
.gs-sum{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:.85rem;color:var(--muted);padding-top:4px}
.gs-sum span b{color:var(--ink);margin-left:6px;font-weight:650;font-variant-numeric:tabular-nums}
/* sidebar */
section[data-testid="stSidebar"] [data-testid="stSidebarNavItems"] a[aria-current="page"]{background:#1F3D5C;box-shadow:inset 3px 0 0 #5FC2BC}
section[data-testid="stSidebar"] [data-testid="stSidebarNavSeparator"]{border-color:#24405E}
[data-testid="stSidebarHeader"] img,[data-testid="stLogo"]{height:3rem!important;max-width:100%}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"],section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p{color:#A9BCC6!important}
.gs-by{color:#A9BCC6;font-size:.8rem;margin:-4px 0 6px}.gs-by b{color:#fff;font-weight:600}
</style>""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("""<div class="gs-by">GIS developer portfolio of <b>Muhammad Safdar</b></div>""", unsafe_allow_html=True)
    st.slider("Map height (px)", 500, 1300, 760, 20, key="map_height", help="Every map on every page")

P = "gisapp/pages/"
pages = {
    "Overview": [st.Page(P + "home.py", title="Home and skill matrix", icon="🏠", default=True)],
    "Python GIS libraries": [
        st.Page(P + "qa.py", title="01 Parcel QA (GeoPandas)", icon="🧭"),
        st.Page(P + "mutation.py", title="02 Mutation engine (Shapely)", icon="✂️"),
        st.Page(P + "etl.py", title="03-04 Data ETL (GDAL, Fiona)", icon="🔄"),
        st.Page(P + "crops.py", title="05 Crop monitoring (Rasterio)", icon="🌾"),
        st.Page(P + "crs.py", title="06 GNSS and CRS (PyProj)", icon="📡"),
        st.Page(P + "network.py", title="07 Network analysis", icon="🛣️"),
        st.Page(P + "geocoder.py", title="08 Geocoding", icon="📍"),
    ],
    "Databases and services": [
        st.Page(P + "database.py", title="10 PostGIS LRMIS and intiqal", icon="🗄️"),
        st.Page(P + "services.py", title="13 OGC services (MapServer)", icon="🌐"),
    ],
    "Web GIS": [st.Page(P + "webmaps.py", title="16-19 Leaflet, OpenLayers, MapLibre, ArcGIS", icon="🗺️")],
    "Flagships": [st.Page(P + "flagship_qa.py", title="Cadastral QA pipeline", icon="🚀")],
    "More code": [st.Page(P + "more_code.py", title="ArcPy, SQL Server, Oracle, .NET, DevOps", icon="🧩")],
}
st.navigation(pages).run()

with st.sidebar:
    st.caption("Synthetic data only, not affiliated with PLRA  \n"
               "[GitHub](https://github.com/safdar404/geoplratest) · [Portfolio](https://safdar404.github.io/) · "
               "[LinkedIn](https://www.linkedin.com/in/safdar-geoai/)")
